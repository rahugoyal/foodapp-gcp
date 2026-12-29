from sqlalchemy import Column, String, Numeric, DateTime, Text, JSON
from sqlalchemy.sql import func
from database import Base

class Payment(Base):
    __tablename__ = "payments"

    payment_id     = Column(String, primary_key=True)
    order_id       = Column(String, nullable=False)
    user_id        = Column(String, nullable=False)
    amount         = Column(Numeric, nullable=False)
    payment_method = Column(String, nullable=False, default="CARD")
    card_last4     = Column(String(4), nullable=True)
    mock_order_id  = Column(String, nullable=True)
    transaction_id = Column(String, nullable=True)
    failure_reason = Column(Text, nullable=True)
    status         = Column(String, nullable=False, default="PENDING")
    created_at     = Column(DateTime, server_default=func.now())
    updated_at     = Column(DateTime, server_default=func.now(), onupdate=func.now())


class PaymentIdempotencyKey(Base):
    """Stores X-Idempotency-Key results so retried refunds never execute twice."""

    __tablename__ = "payment_idempotency_keys"

    idempotency_key  = Column(String(128), primary_key=True)
    user_id          = Column(String, nullable=False, index=True)
    payment_id       = Column(String, nullable=False)
    response_payload = Column(JSON, nullable=False)
    created_at       = Column(DateTime, server_default=func.now())
