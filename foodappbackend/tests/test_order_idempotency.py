"""Phase 2 contract tests: typed error codes and order idempotency model.

Run with the backend virtualenv:
    foodappbackend/.venv/bin/python -m unittest foodappbackend/tests/test_order_idempotency.py -v
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
MODELS_PATH = BACKEND_ROOT / "services" / "order-service" / "models.py"
DATABASE_PATH = BACKEND_ROOT / "services" / "order-service" / "database.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestOrderIdempotencyTable(unittest.TestCase):
    def test_idempotency_key_stores_and_enforces_uniqueness(self) -> None:
        import sys
        from sqlalchemy.exc import IntegrityError

        # Load order-service database.py and models.py in isolation
        db_mod = _load_module("database", DATABASE_PATH)
        sys.modules["database"] = db_mod
        models_mod = _load_module("order_service_models", MODELS_PATH)

        engine = create_engine("sqlite:///:memory:")
        db_mod.Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)

        with Session() as s:
            s.add(models_mod.OrderIdempotencyKey(
                idempotency_key="place:u1:req-1",
                user_id="u1",
                order_id="ORD-ABC12345",
                response_payload={"order_id": "ORD-ABC12345", "status": "PLACED"},
            ))
            s.commit()

            saved = s.query(models_mod.OrderIdempotencyKey).filter_by(
                idempotency_key="place:u1:req-1"
            ).first()
            self.assertIsNotNone(saved)
            self.assertEqual(saved.order_id, "ORD-ABC12345")

            # Duplicate key must be rejected by DB primary key constraint
            s.add(models_mod.OrderIdempotencyKey(
                idempotency_key="place:u1:req-1",
                user_id="u1",
                order_id="ORD-DUP99999",
                response_payload={"order_id": "ORD-DUP99999", "status": "PLACED"},
            ))
            with self.assertRaises(IntegrityError):
                s.commit()


if __name__ == "__main__":
    unittest.main()
