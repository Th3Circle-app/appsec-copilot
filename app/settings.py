"""Config. Copy .env.example to .env and fill in what you need."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = str(ROOT / "corpus")

APP_NAME = os.getenv("APP_NAME", "AppSec Copilot")
FREE_DAILY_LIMIT = int(os.getenv("FREE_DAILY_LIMIT", "10"))
MAX_QUESTION_CHARS = int(os.getenv("MAX_QUESTION_CHARS", "600"))

# Optional: Claude synthesizes answers; without it the RAG falls back to extractive.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Pro API keys -> tier. In-memory stub for now; step 4 moves this to Postgres + Stripe.
# Format in .env:  API_KEYS=key1:pro,key2:pro
API_KEYS: dict[str, str] = dict(
    p.split(":", 1) for p in os.getenv("API_KEYS", "").split(",") if ":" in p
)

# --- database: SQLite by default (zero setup), Postgres in prod via DATABASE_URL ---
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'copilot.db'}")

# --- Stripe (real payments). Unset = billing endpoints return 503. ---
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PRICE_ID = os.getenv("STRIPE_PRICE_ID", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")

# --- observability + crash reporting (step 3), all optional ---
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
