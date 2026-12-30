"""Offline tests for AI table booking & rewards redemption tools."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.tools.booking_tools import book_table, cancel_table_booking
from app.tools.user_tools import redeem_rewards


class TestBookingAndRewardsTools(unittest.TestCase):
    def test_book_table_requires_confirmation_before_posting(self) -> None:
        mock_req = AsyncMock(return_value={
            "restaurant_name": "Spice Garden",
            "slots": [{"time_slot": "20:00", "available": True}],
        })
        with patch("app.tools.booking_tools.backend_request", mock_req):
            out = asyncio.run(
                book_table.ainvoke({
                    "restaurant_id": "RST-001",
                    "booking_date": "2026-12-31",
                    "time_slot": "20:00",
                    "party_size": 4,
                    "confirmed": False,
                })
            )
        self.assertTrue(out.get("confirmation_required"))
        self.assertEqual(mock_req.await_count, 1)  # Only GET slots, no POST booking

    def test_book_table_blocks_unavailable_slot(self) -> None:
        mock_req = AsyncMock(return_value={
            "restaurant_name": "Spice Garden",
            "slots": [
                {"time_slot": "20:00", "available": False},
                {"time_slot": "21:00", "available": True},
            ],
        })
        with patch("app.tools.booking_tools.backend_request", mock_req):
            out = asyncio.run(
                book_table.ainvoke({
                    "restaurant_id": "RST-001",
                    "booking_date": "2026-12-31",
                    "time_slot": "20:00",
                    "confirmed": True,
                })
            )
        self.assertTrue(out.get("error"))
        self.assertEqual(out.get("available_slots"), ["21:00"])

    def test_cancel_booking_requires_confirmation(self) -> None:
        mock_req = AsyncMock()
        with patch("app.tools.booking_tools.backend_request", mock_req):
            out = asyncio.run(cancel_table_booking.ainvoke({"booking_id": "BKG-1234"}))
        self.assertTrue(out.get("confirmation_required"))
        mock_req.assert_not_awaited()

    def test_redeem_rewards_checks_minimum_and_confirmation(self) -> None:
        low = asyncio.run(redeem_rewards.ainvoke({"points": 25}))
        self.assertTrue(low.get("error"))

        mock_req = AsyncMock(return_value={"points_balance": 120})
        with patch("app.tools.user_tools.backend_request", mock_req):
            preview = asyncio.run(redeem_rewards.ainvoke({"points": 50, "confirmed": False}))
        self.assertTrue(preview.get("confirmation_required"))
        self.assertEqual(preview.get("remaining_balance"), 70)
        self.assertEqual(mock_req.await_count, 1)  # Only GET rewards, no POST redeem


if __name__ == "__main__":
    unittest.main()
