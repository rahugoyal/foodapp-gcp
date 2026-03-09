from sqlalchemy import Column, String, Numeric, DateTime, Text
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
