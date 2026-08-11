"""
Database layer (SQLAlchemy).

SQLite by default so the app runs with zero setup; point DATABASE_URL at Postgres
in production and nothing else changes. Holds Pro users (their API key + tier)
and usage events (for the free-tier daily limit), replacing the in-memory stubs.
"""
from __future__ import annotations

import datetime as dt
import secrets

from sqlalchemy import DateTime, String, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app import settings


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    api_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    tier: Mapped[str] = mapped_column(String(16), default="pro")
    created: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


class Usage(Base):
    __tablename__ = "usage_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    identity: Mapped[str] = mapped_column(String(64), index=True)
    ts: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())


_engine = create_engine(settings.DATABASE_URL, future=True)
Base.metadata.create_all(_engine)


def tier_for(api_key: str | None) -> str:
    """Env stub keys win (for demos); otherwise look the key up in the DB."""
    if api_key and api_key in settings.API_KEYS:
        return settings.API_KEYS[api_key]
    if not api_key:
        return "free"
    with Session(_engine) as s:
        user = s.scalar(select(User).where(User.api_key == api_key))
        return user.tier if user else "free"


def count_today(identity: str) -> int:
    since = dt.datetime.utcnow() - dt.timedelta(days=1)
    with Session(_engine) as s:
        return s.scalar(
            select(func.count()).select_from(Usage)
            .where(Usage.identity == identity, Usage.ts >= since)
        ) or 0


def record_usage(identity: str) -> None:
    with Session(_engine) as s:
        s.add(Usage(identity=identity))
        s.commit()


def provision_pro(email: str) -> str:
    """Create (or return existing) a Pro user + API key. Called by the Stripe webhook."""
    with Session(_engine) as s:
        user = s.scalar(select(User).where(User.email == email))
        if user:
            return user.api_key
        key = "pk_" + secrets.token_urlsafe(24)
        s.add(User(email=email, api_key=key, tier="pro"))
        s.commit()
        return key
