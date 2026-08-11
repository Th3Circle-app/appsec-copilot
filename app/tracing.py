"""
Observability (roadmap step 3).

Every question is traced: the (PII-redacted) input, the output, latency, tier,
whether it was grounded, and an estimated cost. Traces are always written to a
local JSONL so you can eval offline; if Langfuse credentials are set they are
also forwarded there. This is what lets you measure quality with numbers and
catch regressions before a user notices.
"""
from __future__ import annotations

import json
import threading
import time

from loguru import logger

from app import settings

_TRACE_FILE = settings.ROOT / "traces.jsonl"
_lock = threading.Lock()

# Claude Sonnet-ish rates for a rough cost signal ($/1M tokens, ~4 chars/token).
_IN_PER_M, _OUT_PER_M = 3.0, 15.0


def estimate_cost_usd(used_llm: bool, chars_in: int, chars_out: int) -> float:
    if not used_llm:
        return 0.0
    tin = (chars_in / 4) / 1_000_000 * _IN_PER_M
    tout = (chars_out / 4) / 1_000_000 * _OUT_PER_M
    return round(tin + tout, 6)


def trace(event: dict) -> None:
    event = {"ts": round(time.time(), 3), **event}
    with _lock:
        with open(_TRACE_FILE, "a") as f:
            f.write(json.dumps(event) + "\n")
    if settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY:
        _forward_langfuse(event)


def _forward_langfuse(event: dict) -> None:
    try:
        from langfuse import Langfuse  # optional dependency
        lf = Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            host=settings.LANGFUSE_HOST,
        )
        lf.trace(
            name="ask",
            input=event.get("question"),
            output=event.get("answer"),
            metadata={k: event.get(k) for k in
                      ("latency_ms", "tier", "grounded", "used_llm", "cost_usd", "pii", "injection")},
        )
    except Exception as e:  # never let observability break the request
        logger.warning(f"langfuse forward skipped: {e}")
