"""Offline unit tests for LLMOps PII redaction & MetricsCollector.

Run:
    cd foodappagents && .venv/bin/python -m unittest tests/test_llmops.py -v
"""

from __future__ import annotations

import unittest

from app.observability.metrics import MetricsCollector
from app.observability.redaction import redact_text, redact_value


class TestPiiRedaction(unittest.TestCase):
    def test_redacts_email_phone_card_jwt_and_api_key(self) -> None:
        raw = (
            "email=rahul@example.com phone=9876543210 card=4111 1111 1111 1111 "
            "key=gsk_1234567890abcdefghij auth=Bearer aaa.bbb.ccc"
        )
        cleaned = redact_text(raw)
        self.assertNotIn("rahul@example.com", cleaned)
        self.assertNotIn("9876543210", cleaned)
        self.assertNotIn("4111 1111", cleaned)
        self.assertNotIn("gsk_1234567890", cleaned)
        self.assertNotIn("aaa.bbb.ccc", cleaned)
        self.assertIn("[REDACTED_EMAIL]", cleaned)
        self.assertIn("[REDACTED_PHONE]", cleaned)
        self.assertIn("[REDACTED_CARD]", cleaned)
        self.assertIn("[REDACTED_KEY]", cleaned)
        self.assertIn("[REDACTED_JWT]", cleaned)

    def test_redacts_sensitive_dict_keys(self) -> None:
        out = redact_value({"password": "secret", "email": "a@b.com", "count": 3})
        self.assertEqual(out["password"], "[REDACTED]")
        self.assertEqual(out["email"], "[REDACTED_EMAIL]")
        self.assertEqual(out["count"], 3)


class TestMetricsCollector(unittest.TestCase):
    def test_tracks_percentiles_hit_rate_and_prometheus_output(self) -> None:
        m = MetricsCollector()
        m.record_request("tier0_rule", 5.0)
        m.record_request("faq_semantic", 18.0)
        m.record_request("tier1_fast", 420.0)
        m.record_request("tier2_deep", 1850.0, is_error=True)
        m.record_fallback()

        snap = m.snapshot()
        self.assertEqual(snap["requests_total"], 4)
        self.assertEqual(snap["fast_or_cache_hit_rate_pct"], 50.0)
        self.assertEqual(snap["error_rate_pct"], 25.0)
        self.assertEqual(snap["fallbacks_total"], 1)
        self.assertGreaterEqual(snap["latency_ms"]["p99"], 1850.0)
        self.assertIn("prompt_version", snap["versions"])

        prom = m.to_prometheus()
        self.assertIn("foodapp_agent_requests_total", prom)
        self.assertIn("foodapp_agent_latency_ms", prom)


if __name__ == "__main__":
    unittest.main()
