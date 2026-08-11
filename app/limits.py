"""
Tiering + free-tier rate limiting, backed by the database.

Tier comes from the DB (or the env stub for demos); the free-tier daily count is
persisted as usage rows, so limits survive restarts and scale across processes.
"""
from __future__ import annotations

from app import db, settings


def tier_for(api_key: str | None) -> str:
    return db.tier_for(api_key)


def check_and_count(identity: str, tier: str) -> tuple[bool, int]:
    """Returns (allowed, remaining_today). Paid tiers are unlimited (remaining = -1)."""
    if tier != "free":
        return True, -1
    used = db.count_today(identity)
    if used >= settings.FREE_DAILY_LIMIT:
        return False, 0
    db.record_usage(identity)
    return True, settings.FREE_DAILY_LIMIT - used - 1
