"""Role-based access control (RBAC) & JWT contract tests for FoodApp.

Tests run offline with zero DB or Redis needed.

Run with the backend virtualenv:
    foodappbackend/.venv/bin/python -m unittest foodappbackend/tests/test_role_based_access.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("JWT_SECRET", "unit-test-secret-only")
os.environ.setdefault("ENVIRONMENT", "development")

BACKEND_ROOT = Path(__file__).resolve().parent.parent
USER_SERVICE_AUTH_PATH = BACKEND_ROOT / "services" / "user-service" / "auth.py"

from jose import jwt  # noqa: E402


def _load_user_auth():
    spec = importlib.util.spec_from_file_location("user_service_auth", USER_SERVICE_AUTH_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


user_auth = _load_user_auth()


class TestUserJwtRoleClaims(unittest.TestCase):
    def test_default_role_is_customer(self) -> None:
        token = user_auth.create_access_token("u1", "a@b.com")
        payload = user_auth.verify_token(token)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["user_id"], "u1")
        self.assertEqual(payload["role"], "customer")

    def test_support_admin_role_preserved(self) -> None:
        token = user_auth.create_access_token("u2", "admin@foodapp.com", role="support_admin")
        payload = user_auth.verify_token(token)
        self.assertEqual(payload["role"], "support_admin")

    def test_delivery_partner_role_preserved(self) -> None:
        token = user_auth.create_access_token("u3", "rider@foodapp.com", role="delivery_partner")
        payload = user_auth.verify_token(token)
        self.assertEqual(payload["role"], "delivery_partner")

    def test_unknown_role_downgrades_to_customer(self) -> None:
        token = user_auth.create_access_token("u4", "hacker@foodapp.com", role="super_ceo")
        payload = user_auth.verify_token(token)
        self.assertEqual(payload["role"], "customer")

    def test_tampered_token_rejected(self) -> None:
        bad = jwt.encode(
            {"user_id": "u1", "email": "x@y.com", "role": "support_admin"},
            "wrong-secret",
            algorithm="HS256",
        )
        self.assertIsNone(user_auth.verify_token(bad))


class TestSupportAgentRoleGuard(unittest.TestCase):
    def test_require_role_blocks_customer_and_allows_admin(self) -> None:
        agents_root = BACKEND_ROOT.parent / "foodappagents"
        sys.path.insert(0, str(agents_root))
        from fastapi import HTTPException
        from app.core.auth import AuthUser, require_role

        checker = require_role("support_admin")
        customer = AuthUser(user_id="u1", email="c@foodapp.com", token="t", role="customer")
        admin = AuthUser(user_id="u2", email="a@foodapp.com", token="t", role="support_admin")

        with self.assertRaises(HTTPException) as ctx:
            checker(customer)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(checker(admin).role, "support_admin")


if __name__ == "__main__":
    unittest.main()
