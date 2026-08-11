"""
Thin wrapper around the vendored appsec_rag engine (the RAG this SaaS is built on).

Builds the vector index once on startup, then answers questions grounded in the
corpus with citations. This is the "AI" layer; main.py wraps it with the
production concerns (auth, limits, logging).
"""
from __future__ import annotations

import threading

from appsec_rag import answer, build_index

from app import settings

_lock = threading.Lock()
_ready = False


def ensure_index() -> None:
    """Build the vector index once (idempotent, thread-safe)."""
    global _ready
    if _ready:
        return
    with _lock:
        if not _ready:
            build_index(settings.CORPUS_DIR)
            _ready = True


def ask(question: str) -> dict:
    ensure_index()
    q = question.strip()[: settings.MAX_QUESTION_CHARS]
    ans = answer(q)
    return {
        "answer": ans.text,
        "citations": list(ans.citations),
        "grounded": bool(ans.citations),
        "used_llm": bool(ans.used_llm),
    }
