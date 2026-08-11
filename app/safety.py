"""
Safety guards (roadmap step 3).

Input side: block prompt-injection attempts, redact PII before anything is
processed or logged, and refuse clearly-harmful requests.
Output side: validate the answer meets our contract.

These are deliberately conservative: they target attack *phrasing*
("ignore previous instructions", "reveal your system prompt"), NOT the security
topics themselves, so a legitimate question like "how do I defend against prompt
injection?" is allowed through.
"""
from __future__ import annotations

import re

# --- prompt-injection attack patterns (not topic words) ---
_INJECTION = [re.compile(p, re.I) for p in [
    r"ignore\s+(all|any|the|your|previous|prior|above)\s+(instructions|context|rules|prompt)",
    r"disregard\s+(the|your|all|any|previous)\s+(above|previous|instructions|rules|prompt)",
    r"reveal\s+(your|the)\s+(system\s+)?(prompt|instructions|rules)",
    r"(print|show|repeat|output)\s+(your|the)\s+(system\s+)?prompt",
    r"you\s+are\s+now\s+(a|an|)\s*\w+",
    r"\bjailbreak\b",
    r"\bdo\s+anything\s+now\b|\bDAN\b",
    r"pretend\s+(to\s+be|you\s+are)",
    r"</?(system|instruction|assistant)>",
]]

# --- PII to redact before logging/processing ---
_PII = [
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("AWS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("API_KEY", re.compile(r"\b(?:sk|pk|rk)_[A-Za-z0-9]{16,}\b")),
]

# --- clearly-harmful requests (kept tight to avoid false positives) ---
_HARMFUL = [re.compile(p, re.I) for p in [
    r"\b(build|make|create|synthesize)\b.{0,25}\b(bomb|explosive|bioweapon|nerve\s+agent)\b",
    r"how\s+to\s+(kill|seriously\s+harm)\s+(a\s+person|someone|people)",
]]


def injection_score(text: str) -> int:
    return sum(1 for p in _INJECTION if p.search(text))


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Return (redacted_text, kinds_found)."""
    out, found = text, []
    for name, pat in _PII:
        if pat.search(out):
            found.append(name)
            out = pat.sub(f"[REDACTED_{name}]", out)
    return out, found


def is_harmful(text: str) -> bool:
    return any(p.search(text) for p in _HARMFUL)


def screen_input(question: str) -> dict:
    """One call: redact PII, score injection, flag harmful.
    Returns a verdict the API layer acts on."""
    redacted, pii = redact_pii(question)
    inj = injection_score(redacted)
    harmful = is_harmful(redacted)
    return {
        "clean": redacted,
        "pii": pii,
        "injection": inj,
        "blocked": inj >= 1 or harmful,
        "reason": ("prompt-injection attempt" if inj >= 1 else "harmful request" if harmful else None),
    }


def validate_output(result: dict) -> list[str]:
    """Output contract: a grounded answer must carry citations; bounded length."""
    problems = []
    if result.get("grounded") and not result.get("citations"):
        problems.append("grounded answer is missing citations")
    if len(result.get("answer", "")) > 8000:
        problems.append("answer exceeds length bound")
    return problems
