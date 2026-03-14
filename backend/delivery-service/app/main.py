import logging
from typing import List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from shared.database import engine, get_db, Base
from shared.auth import get_current_user, get_current_user_id
from shared.schemas import (
    DeliveryPartnerResponse,
    DeliveryLocationUpdate,
    DeliveryStatus,
)
from shared.pubsub import (
    publish_event,
    TOPIC_DELIVERY_ASSIGNED,
    TOPIC_DELIVERY_STATUS_UPDATED,
)
from app.models import DeliveryPartner, DeliveryTracking

logger = logging.getLogger(__name__)

app = FastAPI(title="FoodieApp Delivery Service", version="1.0.0")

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
    return {"status": "healthy", "service": "delivery-service"}


@app.post("/delivery/register", response_model=DeliveryPartnerResponse, status_code=status.HTTP_201_CREATED)
def register_as_delivery_partner(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_id = current_user["user_id"]
    existing = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user_id).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already registered as delivery partner")

    partner = DeliveryPartner(
        user_id=user_id,
        name=current_user.get("name", f"Partner-{user_id}"),
        phone=current_user.get("phone", ""),
        status=DeliveryStatus.AVAILABLE,
    )
    db.add(partner)
    db.commit()
    db.refresh(partner)

    return _partner_response(partner)


@app.get("/delivery/partners/available", response_model=List[DeliveryPartnerResponse])
def get_available_partners(db: Session = Depends(get_db)):
    partners = (
        db.query(DeliveryPartner)
        .filter(DeliveryPartner.status == DeliveryStatus.AVAILABLE, DeliveryPartner.is_active.is_(True))
        .all()
    )
    return [_partner_response(p) for p in partners]


@app.post("/delivery/assign/{order_id}")
def assign_delivery(
    order_id: int,
    db: Session = Depends(get_db),
):
    partner = (
        db.query(DeliveryPartner)
        .filter(DeliveryPartner.status == DeliveryStatus.AVAILABLE, DeliveryPartner.is_active.is_(True))
        .first()
    )
    if not partner:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No delivery partners available",
        )

    partner.status = DeliveryStatus.ASSIGNED
    partner.current_order_id = order_id
    db.commit()

    tracking = DeliveryTracking(
        order_id=order_id,
        delivery_partner_id=partner.id,
        status=DeliveryStatus.ASSIGNED,
        lat=partner.current_lat,
        lng=partner.current_lng,
    )
    db.add(tracking)
    db.commit()

    try:
        publish_event(
            TOPIC_DELIVERY_ASSIGNED,
            {
                "order_id": order_id,
                "delivery_partner_id": partner.id,
                "partner_name": partner.name,
                "partner_phone": partner.phone,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to publish delivery assigned event: {e}")

    return {
        "order_id": order_id,
        "delivery_partner_id": partner.id,
        "partner_name": partner.name,
        "status": DeliveryStatus.ASSIGNED,
    }


@app.put("/delivery/location", response_model=DeliveryPartnerResponse)
def update_location(
    location: DeliveryLocationUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user_id).first()
    if not partner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery partner not found")

    partner.current_lat = location.lat
    partner.current_lng = location.lng
    db.commit()
    db.refresh(partner)

    if partner.current_order_id:
        tracking = DeliveryTracking(
            order_id=partner.current_order_id,
            delivery_partner_id=partner.id,
            status=partner.status,
            lat=location.lat,
            lng=location.lng,
        )
        db.add(tracking)
        db.commit()

        try:
            publish_event(
                TOPIC_DELIVERY_STATUS_UPDATED,
                {
                    "order_id": partner.current_order_id,
                    "delivery_partner_id": partner.id,
                    "status": partner.status,
                    "lat": location.lat,
                    "lng": location.lng,
                },
            )
        except Exception as e:
            logger.warning(f"Failed to publish delivery location event: {e}")

    return _partner_response(partner)


@app.put("/delivery/status/{new_status}")
def update_delivery_status(
    new_status: str,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user_id).first()
    if not partner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery partner not found")

    old_order_id = partner.current_order_id
    partner.status = new_status

    if new_status == DeliveryStatus.DELIVERED:
        partner.total_deliveries += 1
        partner.current_order_id = None
        partner.status = DeliveryStatus.AVAILABLE

    db.commit()
    db.refresh(partner)

    if old_order_id:
        tracking = DeliveryTracking(
            order_id=old_order_id,
            delivery_partner_id=partner.id,
            status=new_status,
            lat=partner.current_lat,
            lng=partner.current_lng,
        )
        db.add(tracking)
        db.commit()

        try:
            publish_event(
                TOPIC_DELIVERY_STATUS_UPDATED,
                {
                    "order_id": old_order_id,
                    "delivery_partner_id": partner.id,
                    "status": new_status,
                    "lat": partner.current_lat,
                    "lng": partner.current_lng,
                },
            )
        except Exception as e:
            logger.warning(f"Failed to publish delivery status event: {e}")

    return {"status": partner.status, "delivery_partner_id": partner.id}


@app.get("/delivery/tracking/{order_id}")
def get_tracking(order_id: int, db: Session = Depends(get_db)):
    records = (
        db.query(DeliveryTracking)
        .filter(DeliveryTracking.order_id == order_id)
        .order_by(DeliveryTracking.timestamp.desc())
        .all()
    )
    return [
        {
            "status": r.status,
            "lat": r.lat,
            "lng": r.lng,
            "timestamp": r.timestamp.isoformat(),
        }
        for r in records
    ]


@app.get("/delivery/me", response_model=DeliveryPartnerResponse)
def get_my_profile(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user_id).first()
    if not partner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not registered as delivery partner")
    return _partner_response(partner)


def _partner_response(partner: DeliveryPartner) -> DeliveryPartnerResponse:
    return DeliveryPartnerResponse(
        id=partner.id,
        user_id=partner.user_id,
        name=partner.name,
        phone=partner.phone,
        status=DeliveryStatus(partner.status),
        current_lat=partner.current_lat,
        current_lng=partner.current_lng,
        rating=partner.rating,
        total_deliveries=partner.total_deliveries,
    )
