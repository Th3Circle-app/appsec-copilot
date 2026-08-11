"""
AppSec Copilot — a production RAG micro-SaaS.

Ask an application-security question, get an answer grounded in a real corpus
with citations. Free tier is rate-limited; a Pro API key unlocks unlimited use.
Built on the vendored appsec_rag engine.

Run:  uvicorn app.main:app --reload
"""
from __future__ import annotations

import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from loguru import logger
from pydantic import BaseModel, Field

from app import billing, limits, metrics, rag, safety, settings, tracing

# crash reporting (step 3), optional — only if a DSN is set and the SDK is present
if settings.SENTRY_DSN:
    try:
        import sentry_sdk
        sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
        logger.info("sentry enabled")
    except Exception as e:
        logger.warning(f"sentry not enabled: {e}")

app = FastAPI(title=settings.APP_NAME)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=settings.MAX_QUESTION_CHARS)


class AskOut(BaseModel):
    answer: str
    citations: list[str]
    grounded: bool
    used_llm: bool
    tier: str
    remaining: int


@app.on_event("startup")
def _startup() -> None:
    rag.ensure_index()
    logger.info(f"{settings.APP_NAME} ready — index built")


@app.get("/health")
def health() -> dict:
    # health check for load balancers / uptime monitors (step 4)
    return {"ok": True, "app": settings.APP_NAME, "index_ready": rag._ready}


@app.get("/api/metrics")
def api_metrics() -> dict:
    # basic metric dashboard feed (step 4): volume, latency, cost, safety events
    return metrics.summarize()


class CheckoutIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)


@app.post("/api/checkout")
def api_checkout(body: CheckoutIn) -> dict:
    """Start a Stripe Checkout for Pro; returns the hosted checkout URL."""
    if not billing.enabled():
        raise HTTPException(status_code=503, detail="Billing is not configured.")
    return {"url": billing.create_checkout(body.email)}


@app.post("/api/stripe/webhook")
async def api_stripe_webhook(request: Request) -> dict:
    """Stripe calls this on payment; we provision the Pro API key."""
    if not billing.enabled():
        raise HTTPException(status_code=503, detail="Billing is not configured.")
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        result = billing.handle_webhook(payload, sig)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"webhook error: {e}")
    if result.get("api_key"):
        logger.info(f"provisioned Pro key for {result['email']}")
    return result


@app.post("/api/ask", response_model=AskOut)
def api_ask(body: AskIn, request: Request) -> AskOut:
    api_key = request.headers.get("x-api-key")
    tier = limits.tier_for(api_key)
    identity = api_key or (request.client.host if request.client else "anon")

    allowed, remaining = limits.check_and_count(identity, tier)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Free daily limit reached. Upgrade to Pro for unlimited questions.",
        )

    # --- safety guard (step 3): redact PII, block injection / harmful before the model sees it ---
    screen = safety.screen_input(body.question)
    if screen["blocked"]:
        tracing.trace({"event": "blocked", "reason": screen["reason"], "tier": tier,
                       "injection": screen["injection"], "pii": screen["pii"]})
        raise HTTPException(status_code=400, detail=f"Request blocked: {screen['reason']}.")

    t0 = time.time()
    result = rag.ask(screen["clean"])
    took_ms = int((time.time() - t0) * 1000)

    # --- output validation (step 3) ---
    problems = safety.validate_output(result)
    if problems:
        logger.warning(f"output validation: {problems}")

    # --- trace every call: input, output, latency, cost, grounded (step 3) ---
    cost = tracing.estimate_cost_usd(result["used_llm"], len(screen["clean"]), len(result["answer"]))
    tracing.trace({
        "event": "ask", "tier": tier, "latency_ms": took_ms,
        "grounded": result["grounded"], "used_llm": result["used_llm"],
        "cost_usd": cost, "pii": screen["pii"], "injection": screen["injection"],
        "output_problems": problems,
        "question": screen["clean"][:200], "answer": result["answer"][:400],
    })
    logger.info(f"ask tier={tier} ms={took_ms} grounded={result['grounded']} "
                f"cost=${cost} pii={screen['pii']} inj={screen['injection']}")
    return AskOut(**result, tier=tier, remaining=remaining)


# serve the web app (landing + ask UI). Mounted last so /api/* and /health win.
app.mount("/", StaticFiles(directory=str(settings.ROOT / "web"), html=True), name="web")
