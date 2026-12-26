# Dellivery NDR Rescue

A five-day pilot that recovers failed deliveries through multilingual web chat. Customers resolve delivery issues in English, Hinglish, Hindi or Tamil. Confirmed changes write back to the TMS. The desk sees everything live and can take over any conversation.

## Quick start

**Requirements:** Python 3.11, Node 20, PostgreSQL 16+ (Docker Compose provided)

```bash
# 1. Clone and configure
cp .env.example backend/.env
# Edit backend/.env — set TMS_API_KEY and MODEL_API_KEY (see below)

# 2. Start PostgreSQL
docker compose up -d db

# 3. Install Python deps and migrate
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt    # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # Linux/Mac
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  .venv/Scripts/alembic upgrade head

# 4. Build frontend
cd ../frontend && npm install
node_modules/.bin/vite build
cd ..

# 5. Start API
cd backend
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  TMS_API_KEY=tms_yourkey ENABLE_EVAL=true \
  .venv/Scripts/uvicorn app.main:app --host 0.0.0.0 --port 8001

# 6. (Optional) Start worker in a second terminal
DATABASE_URL=... TMS_API_KEY=... python -m app.workers.main
```

Open http://localhost:8001 · Default login: `admin@dellivery.in` / `admin1234`

## Getting a Gemini API key (free)

1. Go to [Google AI Studio](https://aistudio.google.com/)
2. Click **Get API key** → Create API key
3. Set `MODEL_API_KEY=AIza...` in `backend/.env`
4. Restart the API

Free tier: `gemini-2.0-flash-lite` at 15 RPM / 1 M TPD — sufficient for the pilot.  
Without a key the bot still works, falling back to human desk handoff for every conversation.

## Getting a sandbox TMS key

```bash
curl -s -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \
  -H 'Content-Type: application/json' -d '{"name":"my-dev"}' | python -m json.tool
# → {"tenant_id":"...","api_key":"tms_...","ndr_events":2000}
```

Set `TMS_API_KEY=tms_...` in `backend/.env`.

## Evaluator hooks

Enable with `ENABLE_EVAL=true`. Two routes, no dashboard auth:

```
POST /api/eval/conversations           {"awb":"...","tms_api_key":"..."}
POST /api/eval/conversations/{id}/messages  {"text":"..."}
```

Supply your own sandbox key. Each key gets an isolated tenant. See [`ARCHITECTURE.md §7`](ARCHITECTURE.md#7-public-evaluation-contract).

## Running the 300-case evaluation

```bash
cd backend
python -m evaluation.runner \
  --data ../raw/sample_conversations.jsonl \
  --tms-key tms_yourkey \
  --base-url http://127.0.0.1:8001 \
  --out ../evaluation/results.json
```

## Project layout

```
backend/
  app/
    api/          # chat, ops, analytics, eval, health, webhooks
    agent/        # orchestrator, Gemini LLM, schemas, templates, date utils
    integrations/ # TMS HTTP client, rate limiter, typed adapters
    safety/       # PII redaction, STOP suppression
    models/       # SQLAlchemy models (16 tables)
    workers/      # polling, TMS writes, reminders, opt-out sync
  migrations/     # Alembic versioned schema
  tests/          # 34 unit + integration tests
frontend/
  src/
    pages/        # Login, Conversations, ConversationDetail, Analytics, Health, Chat
    features/     # Auth context
    components/   # StatusBadge, Spinner
    services/     # API client
evaluation/
  runner.py       # 300-case replay harness
  scenarios.py    # Synthetic regression scenarios
docs/
  discovery.md    # Users, baseline, goals, risks
  decisions.md    # Architecture decisions
  runbook.md      # Operations and troubleshooting
  walkthrough.md  # End-to-end demo guide
```

## Architecture highlights

- **Safety first:** PII is redacted locally before every model call. STOP is durable and blocks all outreach. No raw customer data in logs, traces or model input.
- **Safe writes:** One idempotency key per confirmed proposal, never changed on retry. Reconciliation reads fresh TMS state on unknown outcomes.
- **Rate limiting:** 30 requests/min/key serialized in PostgreSQL — works across multiple API processes and the worker.
- **Durable jobs:** Reminders, handoffs and TMS writes survive restarts. Unique constraint prevents duplicate jobs per episode.
- **Model is for classification only:** Dates, eligibility, STOP, no-promise rules and confirmation logic all stay in Python code.

## Languages

English, Hinglish (Roman-script Hindi), Hindi (Devanagari), Tamil. All customer-facing messages use reviewed multilingual templates.

## Deployment (Railway)

See [`docs/runbook.md`](docs/runbook.md). Set environment variables from `.env.example`. Run migrations before the API starts. Worker runs as a separate service.

## Tests

```bash
cd backend
pytest tests/ -v
```

34 tests covering state machine, PII canaries, rate limiter, date validation, TMS adapters and health endpoint.

## Outstanding risks

- Downstream delivery evidence needed to compute verified rescue % — unavailable at this stage
- Real WhatsApp delivery deferred — web chat only in this pilot
- STOP single-ack interpretation pending ops sign-off
- Live model accuracy requires monitoring in production; eval replay uses a fake TMS

## Feature status

| Area | Status |
|---|---|
| Discovery note (docs/discovery.md) | Done — users, baseline, metrics, scope, risks |
| TMS client: retries, backoff, rate limit, pagination | Done — shared client, 30 req/min in Postgres |
| Idempotent write-back (no double reschedule) | Done — stable key per proposal, reconciliation worker |
| Conversation agent, 5 reasons, 4 languages | Done — Gemini intent-only + code decisions |
| Pincode serviceability check | Done — live TMS check before address confirmation |
| Read-back confirmation before write | Done |
| One reminder, then handoff (45/90 min) | Done — durable jobs, cancelled on reply/takeover |
| Polite close on refusal/abuse | Done |
| Write-back timeline per shipment | Done — append-only events + desk timeline panel |
| Ops console: filters, detail, takeover, metrics | Done |
| Metrics: contacted, resolved, rescue %, median resolution, ₹/rescue | Done |
| Brand config (tone, actions, languages) | Done — seeded on import, editable in desk |
| Safety: PII redaction, no-promise replies, STOP opt-out | Done |
| Eval harness on 300 samples | Built (evaluation/runner.py) — full run pending model key budget |
| Tests | 34 passing (state machine, redaction canaries, rate limit, dates, adapters) |
| Deployment | Docker Compose + Railway-ready Dockerfile; live deploy pending |
| Outbound voice call (bonus) | Not built — deferred by scope |

## AI usage log

- Planning/scoping: the AGENTS.md and ARCHITECTURE.md handoff documents were authored with AI assistance before implementation began.
- Implementation: backend (models, TMS client, orchestrator, workers, APIs), frontend (all pages), migrations, evaluation harness and docs in this repo were generated with AI assistance under human direction, then run and iterated against the live sandbox.
- Verification actually executed by a human-directed loop: Postgres migrations applied, 1,300+ live NDRs ingested with deduplication verified, evaluator hooks exercised with a real sandbox key, STOP behaviour confirmed live, 34 automated tests passing.
- Model use at runtime: Gemini 2.0 Flash Lite classifies intent on PII-redacted text only; all safety decisions live in code.

