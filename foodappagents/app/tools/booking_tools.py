"""AI tools for restaurant table bookings (view, reserve with confirmation gate, cancel)."""

from urllib.parse import quote

from langchain_core.tools import tool

from app.tools.backend_client import backend_request


@tool
async def get_my_bookings() -> dict:
    """List the currently logged-in customer's dining table reservations."""
    return await backend_request("GET", "/api/menu/bookings/me")


@tool
async def book_table(
    restaurant_id: str,
    booking_date: str,
    time_slot: str,
    party_size: int = 2,
    guest_name: str = "",
    confirmed: bool = False,
) -> dict:
    """
    Reserve a table at a FoodApp restaurant.

    SAFETY:
      - When confirmed=False (default), returns a reservation preview and checks slot
        availability WITHOUT creating a booking. Always show this preview to the customer
        and ask them to confirm first.
      - Only call with confirmed=True after the customer explicitly confirms.
    """
    clean_rid = restaurant_id.strip()
    clean_date = booking_date.strip()
    clean_slot = time_slot.strip()
    if not clean_rid or not clean_date or not clean_slot:
        return {"error": True, "detail": "restaurant_id, booking_date (YYYY-MM-DD), and time_slot are required."}
    if party_size < 1 or party_size > 20:
        return {"error": True, "detail": "Party size must be between 1 and 20 guests."}

    # Check live slot availability before previewing or booking
    slots_data = await backend_request(
        "GET",
        f"/api/menu/bookings/slots?restaurant_id={quote(clean_rid)}&date={quote(clean_date)}",
    )
    if slots_data.get("error"):
        return slots_data

    slots = slots_data.get("slots", [])
    match = next((s for s in slots if s.get("time_slot") == clean_slot), None)
    if match and not match.get("available", False):
        available = [s.get("time_slot") for s in slots if s.get("available")]
        return {
            "error": True,
            "error_code": "UNAVAILABLE",
            "detail": f"Slot {clean_slot} is already booked on {clean_date}.",
            "available_slots": available,
        }

    if not confirmed:
        return {
            "confirmation_required": True,
            "restaurant_id": clean_rid,
            "restaurant_name": slots_data.get("restaurant_name", clean_rid),
            "booking_date": clean_date,
            "time_slot": clean_slot,
            "party_size": party_size,
            "guest_name": guest_name.strip() or "Guest",
            "message": "Please confirm these reservation details before I book your table.",
        }

    clean_name = guest_name.strip()
    if not clean_name:
        profile = await backend_request("GET", "/api/users/profile")
        clean_name = str(profile.get("name") or "Guest").strip()

    return await backend_request(
        "POST",
        "/api/menu/bookings",
        json_body={
            "restaurant_id": clean_rid,
            "guest_name": clean_name,
            "booking_date": clean_date,
            "time_slot": clean_slot,
            "party_size": party_size,
        },
    )


@tool
async def cancel_table_booking(booking_id: str, confirmed: bool = False) -> dict:
    """
    Cancel one of the customer's table reservations by booking_id.
    Ask for explicit confirmation (confirmed=False first) before cancelling.
    """
    clean_id = booking_id.strip()
    if not clean_id:
        return {"error": True, "detail": "booking_id is required."}
    if not confirmed:
        return {
            "confirmation_required": True,
            "booking_id": clean_id,
            "message": f"Please confirm you want to cancel table booking {clean_id}.",
        }
    return await backend_request("DELETE", f"/api/menu/bookings/{clean_id}")


BOOKING_TOOLS = [get_my_bookings, book_table, cancel_table_booking]
