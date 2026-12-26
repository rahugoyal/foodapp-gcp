from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class CreatePaymentOrderRequest(BaseModel):
    order_id: str
    user_id:  str
    amount:   float = Field(gt=0)

class ProcessPaymentRequest(BaseModel):
    payment_id:  str
    card_number: str
    expiry:      str
    cvv:         str

class CreatePaymentOrderResponse(BaseModel):
    payment_id:    str
    order_id:      str
    mock_order_id: str
    amount:        float
    status:        str
    message:       str

class ProcessPaymentResponse(BaseModel):
    payment_id:     str
    order_id:       str
    transaction_id: str
    amount:         float
    card_last4:     str
    status:         str
    message:        str

class PaymentStatusResponse(BaseModel):
    payment_id:     str
    order_id:       str
    user_id:        str
    amount:         float
    payment_method: str
    status:         str
    card_last4:     Optional[str]
    transaction_id: Optional[str]
    failure_reason: Optional[str]
    created_at:     datetime

    class Config:
        from_attributes = True

class RefundResponse(BaseModel):
    payment_id: str
    order_id:   str
    amount:     float
    status:     str
    message:    str
