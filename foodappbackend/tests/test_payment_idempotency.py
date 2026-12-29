"""Phase 2 contract tests: payment refund idempotency model.

Run with the backend virtualenv:
    foodappbackend/.venv/bin/python -m unittest foodappbackend/tests/test_payment_idempotency.py -v
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
MODELS_PATH = BACKEND_ROOT / "services" / "payment-service" / "models.py"
DATABASE_PATH = BACKEND_ROOT / "services" / "payment-service" / "database.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestPaymentIdempotencyTable(unittest.TestCase):
    def test_refund_idempotency_key_enforces_uniqueness(self) -> None:
        db_mod = _load_module("payment_database", DATABASE_PATH)
        sys.modules["database"] = db_mod
        models_mod = _load_module("payment_service_models", MODELS_PATH)

        engine = create_engine("sqlite:///:memory:")
        db_mod.Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)

        with Session() as s:
            s.add(models_mod.PaymentIdempotencyKey(
                idempotency_key="refund:PAY-1234",
                user_id="u1",
                payment_id="PAY-1234",
                response_payload={
                    "payment_id": "PAY-1234",
                    "order_id": "ORD-1",
                    "amount": 250.0,
                    "status": "REFUNDED",
                    "message": "Refund processed successfully!",
                },
            ))
            s.commit()

            saved = s.query(models_mod.PaymentIdempotencyKey).filter_by(
                idempotency_key="refund:PAY-1234"
            ).first()
            self.assertIsNotNone(saved)
            self.assertEqual(saved.payment_id, "PAY-1234")

            s.add(models_mod.PaymentIdempotencyKey(
                idempotency_key="refund:PAY-1234",
                user_id="u1",
                payment_id="PAY-1234",
                response_payload={},
            ))
            with self.assertRaises(IntegrityError):
                s.commit()


if __name__ == "__main__":
    unittest.main()
