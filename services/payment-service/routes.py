import sys
sys.path.insert(0, "/Users/rahul/foodapp/services/payment-service")
sys.path.insert(1, "/Users/rahul/foodapp")

import os
import uuid
import random
import re
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from typing import Optional
from jose import JWTError, jwt
from datetime import datetime
import json
from google.cloud import pubsub_v1

PROJECT_ID    = os.getenv("PROJECT_ID", "foodapp-demo-2025")
PAYMENT_TOPIC = os.getenv("PAYMENT_TOPIC", "order-notifications")

def publish_payment_event(data: dict):
    try:
        publisher  = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(PROJECT_ID, PAYMENT_TOPIC)
        publisher.publish(topic_path, json.dumps(data).encode("utf-8"))
        print(f"✅ Payment event published: {data}")
    except Exception as e:
        print(f"❌ Pub/Sub error: {e}")


from database import get_db
from models import Payment
from schemas import (
    CreatePaymentOrderRequest, CreatePaymentOrderResponse,
    ProcessPaymentRequest, ProcessPaymentResponse,
    PaymentStatusResponse, RefundResponse
)

router = APIRouter()

JWT_SECRET    = os.getenv("JWT_SECRET", "foodapp-jwt-secret-key-2025")
JWT_ALGORITHM = "HS256"

def get_current_user_id(authorization: Optional[str] = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload["user_id"]
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def generate_payment_id()     -> str: return "PAY-"      + uuid.uuid4().hex[:8].upper()
def generate_mock_order_id()  -> str: return "MOCK_ORD-" + uuid.uuid4().hex[:12].upper()
def generate_transaction_id() -> str: return "TXN-"      + uuid.uuid4().hex[:12].upper()

def validate_card(card_number: str, expiry: str, cvv: str) -> tuple[bool, str]:
    card = card_number.replace(" ", "")
    if not re.match(r"^\d{16}$", card):
        return False, "Invalid card number — must be 16 digits"
    if not re.match(r"^(0[1-9]|1[0-2])\/\d{2}$", expiry):
        return False, "Invalid expiry — use MM/YY format"
    month, year = expiry.split("/")
    if datetime(2000 + int(year), int(month), 1) < datetime.now():
        return False, "Card has expired"
    if not re.match(r"^\d{3}$", cvv):
        return False, "Invalid CVV — must be 3 digits"
    if card == "4000000000000002":
        return False, "Card declined by bank"
    return True, ""

@router.post("/payments/create-order", response_model=CreatePaymentOrderResponse)
def create_payment_order(req: CreatePaymentOrderRequest, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    existing = db.query(Payment).filter(Payment.order_id == req.order_id, Payment.status == "SUCCESS").first()
    if existing:
        raise HTTPException(status_code=400, detail="Order already paid")
    payment = Payment(
        payment_id=generate_payment_id(), order_id=req.order_id,
        user_id=req.user_id, amount=req.amount,
        payment_method="CARD", mock_order_id=generate_mock_order_id(), status="PENDING"
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return CreatePaymentOrderResponse(
        payment_id=payment.payment_id, order_id=payment.order_id,
        mock_order_id=payment.mock_order_id, amount=float(payment.amount),
        status=payment.status, message="Payment order created. Proceed to pay."
    )

@router.post("/payments/process", response_model=ProcessPaymentResponse)
def process_payment(req: ProcessPaymentRequest, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    payment = db.query(Payment).filter(Payment.payment_id == req.payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.status == "SUCCESS":
        raise HTTPException(status_code=400, detail="Payment already processed")
    is_valid, error_msg = validate_card(req.card_number, req.expiry, req.cvv)
    if not is_valid:
        payment.status = "FAILED"
        payment.failure_reason = error_msg
        db.commit()
        raise HTTPException(status_code=402, detail=error_msg)
    guaranteed = req.card_number.replace(" ", "") == "4111111111111111"
    success    = guaranteed or (random.random() < 0.95)
    card_last4 = req.card_number.replace(" ", "")[-4:]
    if success:
        payment.status = "SUCCESS"
        payment.card_last4 = card_last4
        payment.transaction_id = generate_transaction_id()
        payment.failure_reason = None
        publish_payment_event({
            "order_id": payment.order_id,
            "status":   "PAYMENT_SUCCESS",
            "amount":   float(payment.amount),
            "message":  f"Payment of Rs.{payment.amount} successful!"
        })
    else:
        payment.status = "FAILED"
        payment.card_last4 = card_last4
        payment.failure_reason = "Transaction declined by bank. Please try again."
        publish_payment_event({
            "order_id": payment.order_id,
            "status":   "PAYMENT_FAILED",
            "amount":   float(payment.amount),
            "message":  "Payment failed! Please try again."
        })
    db.commit()
    db.refresh(payment)
    if not success:
        raise HTTPException(status_code=402, detail=payment.failure_reason)
    return ProcessPaymentResponse(
        payment_id=payment.payment_id, order_id=payment.order_id,
        transaction_id=payment.transaction_id, amount=float(payment.amount),
        card_last4=payment.card_last4, status=payment.status, message="Payment successful!"
    )

@router.get("/payments/{order_id}", response_model=PaymentStatusResponse)
def get_payment_status(order_id: str, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    payment = db.query(Payment).filter(Payment.order_id == order_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="No payment found for this order")
    return payment

@router.post("/payments/refund/{payment_id}", response_model=RefundResponse)
def refund_payment(payment_id: str, db: Session = Depends(get_db), current_user_id: str = Depends(get_current_user_id)):
    payment = db.query(Payment).filter(Payment.payment_id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.status != "SUCCESS":
        raise HTTPException(status_code=400, detail=f"Cannot refund — payment status is: {payment.status}")
    payment.status = "REFUNDED"
    db.commit()
    db.refresh(payment)
    return RefundResponse(
        payment_id=payment.payment_id, order_id=payment.order_id,
        amount=float(payment.amount), status=payment.status,
        message="Refund processed successfully!"
    )
