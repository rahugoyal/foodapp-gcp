import logging
import uuid

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from shared.database import engine, get_db, Base
from shared.auth import get_current_user_id
from shared.schemas import (
    PaymentInitRequest,
    PaymentInitResponse,
    PaymentConfirmRequest,
    PaymentResponse,
    PaymentStatus,
)
from shared.pubsub import publish_event, TOPIC_PAYMENT_COMPLETED, TOPIC_PAYMENT_FAILED
from app.models import Payment

logger = logging.getLogger(__name__)

app = FastAPI(title="FoodieApp Payment Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "payment-service"}


@app.post("/payments/initiate", response_model=PaymentInitResponse)
def initiate_payment(
    request: PaymentInitRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Payment)
        .filter(
            Payment.order_id == request.order_id,
            Payment.user_id == user_id,
            Payment.status.in_(["pending", "processing"]),
        )
        .first()
    )
    if existing:
        return PaymentInitResponse(
            payment_id=existing.id,
            order_id=existing.order_id,
            amount=existing.amount,
            payment_method=existing.payment_method,
            status=PaymentStatus(existing.status),
            transaction_id=existing.transaction_id,
            gateway_url=f"/payments/gateway/{existing.id}",
        )

    # In production, fetch order amount from order-service
    # For now, create payment record
    payment = Payment(
        order_id=request.order_id,
        user_id=user_id,
        amount=0.0,  # Will be set from order service
        payment_method=request.payment_method,
        status="processing",
        transaction_id=f"TXN-{uuid.uuid4().hex[:12].upper()}",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return PaymentInitResponse(
        payment_id=payment.id,
        order_id=payment.order_id,
        amount=payment.amount,
        payment_method=payment.payment_method,
        status=PaymentStatus(payment.status),
        transaction_id=payment.transaction_id,
        gateway_url=f"/payments/gateway/{payment.id}",
    )


@app.post("/payments/confirm", response_model=PaymentResponse)
def confirm_payment(
    request: PaymentConfirmRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == request.payment_id, Payment.user_id == user_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")

    if payment.status == "completed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment already completed")

    # Simulate payment gateway verification
    payment.status = "completed"
    payment.transaction_id = request.transaction_id
    db.commit()
    db.refresh(payment)

    try:
        publish_event(
            TOPIC_PAYMENT_COMPLETED,
            {
                "payment_id": payment.id,
                "order_id": payment.order_id,
                "user_id": user_id,
                "amount": payment.amount,
                "transaction_id": payment.transaction_id,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to publish payment completed event: {e}")

    return PaymentResponse(
        id=payment.id,
        order_id=payment.order_id,
        amount=payment.amount,
        payment_method=payment.payment_method,
        status=PaymentStatus(payment.status),
        transaction_id=payment.transaction_id,
        created_at=payment.created_at,
    )


@app.post("/payments/{payment_id}/fail")
def fail_payment(
    payment_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.user_id == user_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")

    payment.status = "failed"
    db.commit()

    try:
        publish_event(
            TOPIC_PAYMENT_FAILED,
            {
                "payment_id": payment.id,
                "order_id": payment.order_id,
                "user_id": user_id,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to publish payment failed event: {e}")

    return {"status": "failed", "payment_id": payment.id}


@app.get("/payments/order/{order_id}", response_model=PaymentResponse)
def get_payment_by_order(
    order_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order_id, Payment.user_id == user_id)
        .order_by(Payment.created_at.desc())
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")

    return PaymentResponse(
        id=payment.id,
        order_id=payment.order_id,
        amount=payment.amount,
        payment_method=payment.payment_method,
        status=PaymentStatus(payment.status),
        transaction_id=payment.transaction_id,
        created_at=payment.created_at,
    )
