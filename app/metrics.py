"""
Metrics (roadmap step 4): aggregate the trace log into the numbers you'd watch
in production, request volume, latency, grounded rate, cost, and how many
injection/PII events the safety layer caught. Served at /api/metrics and rendered
at /dashboard.html.
"""
from __future__ import annotations

import json

from app import settings

_TRACE_FILE = settings.ROOT / "traces.jsonl"


def _percentile(values: list[int], p: float) -> int:
    if not values:
        return 0
    s = sorted(values)
    return s[min(len(s) - 1, int(len(s) * p))]


def summarize() -> dict:
    asks = blocked = grounded = llm = injection = pii = 0
    latencies: list[int] = []
    cost = 0.0

    if _TRACE_FILE.exists():
        for line in _TRACE_FILE.read_text().splitlines():
            try:
                e = json.loads(line)
            except Exception:
                continue
            if e.get("event") == "blocked":
                blocked += 1
                injection += 1 if e.get("injection") else 0
                continue
            if e.get("event") == "ask":
                asks += 1
                grounded += 1 if e.get("grounded") else 0
                llm += 1 if e.get("used_llm") else 0
                cost += e.get("cost_usd") or 0.0
                injection += 1 if e.get("injection") else 0
                pii += 1 if e.get("pii") else 0
                if e.get("latency_ms") is not None:
                    latencies.append(int(e["latency_ms"]))

    return {
        "total_asks": asks,
        "blocked_requests": blocked,
        "grounded_rate": round(grounded / asks, 3) if asks else 0.0,
        "synthesized_rate": round(llm / asks, 3) if asks else 0.0,
        "avg_latency_ms": round(sum(latencies) / len(latencies)) if latencies else 0,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "total_cost_usd": round(cost, 4),
        "injection_attempts": injection,
        "pii_events": pii,
    }
