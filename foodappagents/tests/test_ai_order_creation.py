"""Offline tests for AI Order Creation safety patterns (Feature 4).

Run:
    cd foodappagents && .venv/bin/python -m unittest tests/test_ai_order_creation.py -v
"""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.core.auth import AuthUser
from app.tools.backend_client import set_tool_user
from app.tools.cart_tools import _cart_idempotency_key, place_cart_order


class TestAiOrderCreationSafety(unittest.TestCase):
    def setUp(self) -> None:
        set_tool_user(AuthUser(user_id="u-test-1", email="u@foodapp.com", token="tok"))

    def test_idempotency_key_is_deterministic_and_address_sensitive(self) -> None:
        items = {"i1": {"name": "Biryani", "price": 250, "quantity": 1}}
        k1 = _cart_idempotency_key("u-test-1", items, "MG Road, Bengaluru")
        k2 = _cart_idempotency_key("u-test-1", items, "  mg road, bengaluru  ")
        k3 = _cart_idempotency_key("u-test-1", items, "Koramangala, Bengaluru")
        self.assertEqual(k1, k2)
        self.assertNotEqual(k1, k3)

    def test_unconfirmed_call_returns_quote_without_placing_order(self) -> None:
        mock_req = AsyncMock(return_value={
            "items": {"i1": {"name": "Chicken Biryani", "price": 280, "quantity": 2}},
            "total": 560.0,
        })
        with patch("app.tools.cart_tools.backend_request", mock_req):
            out = asyncio.run(place_cart_order.ainvoke({
                "delivery_address": "Indiranagar, Bengaluru",
                "confirmed": False,
            }))
        self.assertEqual(out["status"], "NEEDS_CONFIRMATION")
        self.assertEqual(out["total_amount"], 560.0)
        # Only GET /api/cart/... was called — NEVER POST /api/orders/place!
        self.assertEqual(mock_req.call_count, 1)
        self.assertEqual(mock_req.call_args.args[0], "GET")

    def test_confirmed_call_sends_idempotency_key_and_handles_timeout_honestly(self) -> None:
        mock_req = AsyncMock(side_effect=[
            {"items": {"i1": {"name": "Dosa", "price": 120, "quantity": 1}}, "total": 120.0},
            {"error": True, "error_code": "TIMEOUT", "detail": "timed out"},
        ])
        with patch("app.tools.cart_tools.backend_request", mock_req):
            out = asyncio.run(place_cart_order.ainvoke({
                "delivery_address": "Jayanagar, Bengaluru",
                "confirmed": True,
            }))
        self.assertFalse(out["placed"])
        self.assertEqual(out["error_code"], "TIMEOUT")
        self.assertIn("idempotency_key", out)
        # Second call must be POST /api/orders/place with X-Idempotency-Key
        self.assertEqual(mock_req.call_args_list[1].args[:2], ("POST", "/api/orders/place"))
        self.assertTrue(mock_req.call_args_list[1].kwargs["idempotency_key"].startswith("place:u-test-1:"))


if __name__ == "__main__":
    unittest.main()
