import os
import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from models import LockRequest, ConfirmRequest, ReleaseRequest
from redis_lock import (
    acquire_lock, release_lock,
    confirm_booking, get_table_status,
    get_restaurant_availability
)

load_dotenv()

app = FastAPI(title="Booking Service - Distributed Locking")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.get("/health")
def health():
    return {"status": "healthy", "service": "booking-service"}

# ── LOCK ENDPOINTS ────────────────────────────────────────

@app.post("/booking/lock")
def lock_table(request: LockRequest):
    """
    Try to acquire distributed lock on a table
    Uses Redis SETNX - only ONE user can hold lock
    """
    result = acquire_lock(
        restaurant_id = request.restaurant_id,
        table_id      = request.table_id,
        user_id       = request.user_id,
        duration_mins = request.duration_mins
    )

    if not result["success"]:
        raise HTTPException(status_code=409, detail=result)

    return result

@app.delete("/booking/lock")
def release_table_lock(request: ReleaseRequest):
    """Release lock - only lock owner can release"""
    result = release_lock(
        restaurant_id = request.restaurant_id,
        table_id      = request.table_id,
        user_id       = request.user_id
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result)

    return result

@app.post("/booking/confirm")
def confirm_table_booking(request: ConfirmRequest):
    """Convert temporary lock to permanent booking"""
    result = confirm_booking(
        restaurant_id = request.restaurant_id,
        table_id      = request.table_id,
        user_id       = request.user_id,
        booking_time  = request.booking_time,
        guests        = request.guests
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result)

    return result

# ── AVAILABILITY ENDPOINTS ────────────────────────────────

@app.get("/booking/availability/{restaurant_id}")
def get_availability(restaurant_id: str, total_tables: int = 10):
    """Get all table statuses for a restaurant"""
    tables = get_restaurant_availability(restaurant_id, total_tables)
    
    available = len([t for t in tables if t["status"] == "available"])
    locked    = len([t for t in tables if t["status"] == "locked"])
    booked    = len([t for t in tables if t["status"] == "booked"])

    return {
        "restaurant_id" : restaurant_id,
        "total_tables"  : total_tables,
        "available"     : available,
        "locked"        : locked,
        "booked"        : booked,
        "tables"        : tables
    }

@app.get("/booking/table/{restaurant_id}/{table_id}")
def get_table(restaurant_id: str, table_id: str):
    """Get status of a specific table"""
    return get_table_status(restaurant_id, table_id)
