# Dellivery NDR Rescue

A five-day pilot that recovers failed deliveries through multilingual web chat. Customers resolve delivery issues in English, Hinglish, Hindi or Tamil. Confirmed changes write back to the TMS. The desk sees everything and can take over any conversation.

## Quick start

**Requirements:** Python 3.11, Node 20, PostgreSQL 16+ (or Docker Compose).

```bash
# 1. Clone and configure
cp .env.example backend/.env
# Edit backend/.env with your TMS_API_KEY and MODEL_API_KEY

# 2. Start PostgreSQL (or use your own)
docker compose up -d db

# 3. Install and migrate
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue .venv/Scripts/alembic upgrade head

# 4. Start API
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  TMS_API_KEY=your_key ENABLE_EVAL=true \
  .venv/Scripts/uvicorn app.main:app --host 0.0.0.0 --port 8001

# 5. Build and serve frontend
cd ../frontend && npm install && npm run build
# (The backend serves frontend/dist automatically)

# 6. Run tests
cd ../backend && .venv/Scripts/pytest tests/ -v
```

Default desk login: `admin@dellivery.in` / `admin1234`

## Evaluator hooks

Enable with `ENABLE_EVAL=true`. Two routes, no dashboard auth required:

```
POST /api/eval/conversations           {"awb":"...","tms_api_key":"..."}
POST /api/eval/conversations/{id}/messages  {"text":"..."}
```

Supply your own sandbox key. Each key gets an isolated tenant. See [ARCHITECTURE.md](ARCHITECTURE.md#7-public-evaluation-contract) for the full contract.

## Sandbox

Create a development tenant:
```bash
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \
  -H 'Content-Type: application/json' -d '{"name":"my-dev"}'
```

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md). Key points:
- FastAPI + SQLAlchemy + PostgreSQL backend.
- React + TypeScript + Vite + Tailwind frontend, served from the same origin.
- Shared TMS client with rolling-window rate limit (30 req/min/key) serialized in PostgreSQL.
- Safe write protocol: idempotency key set at proposal confirmation, never changed on retry.
- Durable worker jobs for TMS writes, reminders, handoffs and opt-out sync.
- Local redaction before every model call. No PII in traces, logs or model input.

## Languages

English, Hinglish (Roman-script Hindi), Hindi (Devanagari), Tamil. The model classifies intent and language. All customer-facing text uses reviewed multilingual templates.

## Tests

```bash
pytest tests/ -v                   # all unit + integration tests
pytest tests/test_orchestrator.py  # conversation state machine
pytest tests/test_safety.py        # PII redaction canaries
```

## Deployment

The app targets Railway. Set the environment variables from `.env.example`. Run migrations before starting the API. The worker runs as a separate process (`python -m app.workers.main`).

## Outstanding risks

- Downstream delivery evidence needed to compute verified rescue %. Currently unavailable.
- Real WhatsApp delivery deferred — web chat only in this pilot.
- Language model accuracy measured in evaluation replay; live accuracy requires separate monitoring.
- STOP interpretation (single ack, no resume) pending ops sign-off.
