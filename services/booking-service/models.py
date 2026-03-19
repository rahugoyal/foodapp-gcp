from pydantic import BaseModel
from typing import Optional

class LockRequest(BaseModel):
    restaurant_id : str
    table_id      : str
    user_id       : str
    duration_mins : int = 10  # lock for 10 mins

class ConfirmRequest(BaseModel):
    restaurant_id : str
    table_id      : str
    user_id       : str
    booking_time  : str  # "2026-03-15T19:00:00"
    guests        : int = 2

class ReleaseRequest(BaseModel):
    restaurant_id : str
    table_id      : str
    user_id       : str

class Table(BaseModel):
    table_id      : str
    capacity      : int
    status        : str  # "available", "locked", "booked"
    locked_by     : Optional[str] = None
    expires_in    : Optional[int] = None  # seconds
