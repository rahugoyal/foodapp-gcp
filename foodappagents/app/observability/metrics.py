"""LLMOps Pillar 2 — Lightweight In-Process Metrics & Latency Percentiles.

Tracks without external SaaS lock-in:
  - Request count by route/status/tier (tier0_rule, faq_exact, faq_semantic, tier1_fast, tier2_deep)
  - Latency samples (sliding window) -> real p50 / p95 / p99 in ms
  - Error count & LLM fallback count
  - Correlated model_version, prompt_version, policy_version

Exposed in both:
  - JSON summary: `GET /agent/metrics` (easy to read & inspect)
  - Prometheus format: `GET /metrics` (plug straight into Grafana / Cloud Monitoring)
"""

from __future__ import annotations

import threading
from collections import Counter, deque
from typing import Any

from app.agents.prompts import PROMPT_VERSION
from app.core.config import get_settings

MAX_LATENCY_SAMPLES = 500
POLICY_VERSION = "v1.0"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round((pct / 100.0) * (len(ordered) - 1))))
    return round(ordered[idx], 1)


class MetricsCollector:
    """Thread-safe metrics aggregator for production LLMOps."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_by_route: Counter[str] = Counter()
        self.errors_total: int = 0
        self.fallbacks_total: int = 0
        self.cache_hits: int = 0
        self.cache_misses: int = 0
        self._latencies_ms: deque[float] = deque(maxlen=MAX_LATENCY_SAMPLES)

    def record_request(self, route: str, latency_ms: float, is_error: bool = False) -> None:
        with self._lock:
            self.requests_by_route[route] += 1
            self._latencies_ms.append(float(latency_ms))
            if route in {"faq_exact", "faq_semantic", "tier0_rule"}:
                self.cache_hits += 1
            else:
                self.cache_misses += 1
            if is_error:
                self.errors_total += 1

    def record_fallback(self) -> None:
        with self._lock:
            self.fallbacks_total += 1

    def snapshot(self) -> dict[str, Any]:
        settings = get_settings()
        with self._lock:
            samples = list(self._latencies_ms)
            total = sum(self.requests_by_route.values())
            hit_rate = round((self.cache_hits / total) * 100, 1) if total else 0.0
            error_rate = round((self.errors_total / total) * 100, 1) if total else 0.0
            return {
                "versions": {
                    "service": settings.service_version,
                    "prompt_version": PROMPT_VERSION,
                    "policy_version": POLICY_VERSION,
                    "primary_model": settings.litellm_model,
                    "fast_model": settings.litellm_fast_model,
                },
                "requests_total": total,
                "by_route": dict(self.requests_by_route),
                "fast_or_cache_hit_rate_pct": hit_rate,
                "errors_total": self.errors_total,
                "error_rate_pct": error_rate,
                "fallbacks_total": self.fallbacks_total,
                "latency_ms": {
                    "samples": len(samples),
                    "p50": _percentile(samples, 50),
                    "p95": _percentile(samples, 95),
                    "p99": _percentile(samples, 99),
                },
            }

    def to_prometheus(self) -> str:
        s = self.snapshot()
        lines = [
            "# HELP foodapp_agent_requests_total Total chat requests by routing tier",
            "# TYPE foodapp_agent_requests_total counter",
        ]
        for route, count in s["by_route"].items():
            lines.append(f'foodapp_agent_requests_total{{route="{route}"}} {count}')
        lines += [
            "# HELP foodapp_agent_errors_total Total failed agent requests",
            "# TYPE foodapp_agent_errors_total counter",
            f'foodapp_agent_errors_total {s["errors_total"]}',
            "# HELP foodapp_agent_fallbacks_total Total LLM fallback invocations",
            "# TYPE foodapp_agent_fallbacks_total counter",
            f'foodapp_agent_fallbacks_total {s["fallbacks_total"]}',
            "# HELP foodapp_agent_latency_ms Agent latency percentiles in ms",
            "# TYPE foodapp_agent_latency_ms gauge",
            f'foodapp_agent_latency_ms{{quantile="0.5"}} {s["latency_ms"]["p50"]}',
            f'foodapp_agent_latency_ms{{quantile="0.95"}} {s["latency_ms"]["p95"]}',
            f'foodapp_agent_latency_ms{{quantile="0.99"}} {s["latency_ms"]["p99"]}',
        ]
        return "\n".join(lines) + "\n"


_collector = MetricsCollector()


def get_metrics() -> MetricsCollector:
    return _collector
