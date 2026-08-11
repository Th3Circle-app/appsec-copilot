# AppSec Copilot

**A production RAG micro-SaaS: ask an application-security question, get an answer grounded in a real corpus with a citation for every source.** Free tier is rate-limited; a Pro API key unlocks unlimited use.

This is the capstone that ties the full AI-engineering stack together, a real deployable product, not a tutorial toy. It's built on my own retrieval engine ([appsec-rag](https://github.com/Th3Circle-app/appsec-rag)) and hardened the way the rest of my security work is.

```
browser  ─►  FastAPI  ─►  auth + tier + rate limit  ─►  RAG (retrieve → cite → answer)  ─►  cited answer
                                    │
                              request logging (latency, tier, grounded?)
```

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # optional: add ANTHROPIC_API_KEY for synthesized answers
uvicorn app.main:app --reload
# open http://localhost:8000
```

Or with Docker:

```bash
docker build -t appsec-copilot . && docker run -p 8000:8000 appsec-copilot
```

## The product

- **Free tier** — 10 cited answers a day, no signup, from the built-in AppSec corpus (SSRF, access control, injection, secrets/crypto, agent/MCP security).
- **Pro** — unlimited questions + API access via an `x-api-key` header (upload-your-own-docs is the next feature).
- **Honest by design** — off-topic questions get "I don't have that in my sources" instead of a hallucination, and the prompt is hardened against indirect prompt injection.

```bash
# API
curl -s localhost:8000/api/ask -H 'content-type: application/json' \
  -d '{"question":"how do I fix an SSRF?"}' | jq
# Pro (unlimited):
curl -s localhost:8000/api/ask -H 'content-type: application/json' -H 'x-api-key: demo-pro-key' \
  -d '{"question":"how do I fix an SSRF?"}' | jq
```

## Observability, safety & eval (step 3)

- **Tracing** — every question is traced to `traces.jsonl` (redacted input, output, latency, tier, grounded?, estimated cost), and forwarded to **Langfuse** if keys are set.
- **Safety guard** (`app/safety.py`) — blocks prompt-injection *attacks* (while allowing legitimate questions *about* injection), redacts PII (email/phone/SSN/keys) before anything is processed or logged, refuses clearly-harmful requests, and validates the output contract.
- **Sentry** — runtime crash capture if `SENTRY_DSN` is set.
- **Eval harness** — `python -m eval.run_eval` scores retrieval accuracy + honesty against a labelled dataset (100% / 100% today), with optional Claude LLM-judge grounded-ness scoring, and exits non-zero below threshold so CI can gate on it.

## Monitoring & deploy (step 4)

- **Health check** `GET /health`, **metrics** `GET /api/metrics`, and a live **dashboard** at `/dashboard.html` (volume, latency p95, grounded rate, cost, injection/PII events caught).
- **CI/CD** — `.github/workflows/ci.yml` installs, compiles, runs the eval gate, and builds the Docker image on every push.
- **Deploy** — `Dockerfile`, `docker-compose.yml`, and `fly.toml` (one-command Fly.io deploy with HTTPS + health checks).

## How it maps to the AI-engineering roadmap

| Roadmap step | Here |
|---|---|
| **1. Python + LLM APIs + system thinking** | the RAG engine + BYO-Claude answer synthesis |
| **2. Backend + RAG (FastAPI, chunking, embeddings, vector DB)** | `app/` FastAPI over ChromaDB, in `appsec_rag/` |
| **3. Production (eval, safety, observability)** | tracing + cost, eval harness with LLM-judge + gate, prompt-injection block, PII redaction, output validation, Sentry |
| **4. Deploy + monitor (web UI, auth, pricing, CI/CD)** | web app, API-key tiers + free/Pro gate, `/health` + metrics dashboard, CI/CD, Docker, `fly.toml` |

## Billing & data (SaaS stack)

- **Postgres** (`app/db.py`) — SQLAlchemy models for users and usage; tiering + the free-tier daily limit are DB-backed and persistent. SQLite by default (zero setup); set `DATABASE_URL=postgresql+psycopg2://…` for Postgres, nothing else changes.
- **Stripe** (`app/billing.py`) — `POST /api/checkout` opens a hosted Checkout for Pro; `POST /api/stripe/webhook` provisions a Pro API key on payment. Gated on `STRIPE_SECRET_KEY` + `STRIPE_PRICE_ID`, so the app runs fine unconfigured.

## The finish line (needs your keys)

Everything's built; these are the parts that require *you* to hold the credentials, which is exactly the roadmap's point ("show you can independently deploy"):

1. **Deploy it live** — `fly deploy` (or AWS) for a real HTTPS URL.
2. **Add Stripe keys** — create a $12/mo Price, set `STRIPE_*`, and it takes real payments.
3. **Point at Postgres** (or keep SQLite) — set `DATABASE_URL`.
4. **`git init` + push public** to GitHub so it's on your portfolio.
5. Optional: Tailwind restyle, and an "upload your own docs" feature.

Built by Harrison C. Songolo · [xkaii.studio](https://xkaii.studio).
