# Dellivery NDR Rescue

Multilingual chat that recovers failed COD deliveries. When a courier files an NDR (non-delivery report), the customer gets a web-chat link in English, Hinglish, Hindi or Tamil; the bot collects a structured fix — reschedule slot, corrected address with live pincode serviceability, prepaid switch, or confirmed return — reads it back for explicit confirmation, and writes it once to the TMS. A live ops console shows every conversation, shipment and append-only timeline, and lets an agent take over any thread. Safety is enforced in code: PII is redacted before any model call, refunds/discounts are never promised, and STOP durably suppresses all further outreach.

**Three-line summary (submission form):**

> Dellivery NDR Rescue recovers failed COD deliveries through multilingual chat (English, Hinglish, Hindi, Tamil), writes confirmed fixes — reschedule, address correction with live pincode serviceability, prepaid switch, RTO — idempotently back to the TMS, and gives the desk a live console with takeover, timelines and metrics. FastAPI + PostgreSQL + Gemini Flash Lite (intent classification only, on PII-redacted text) with a React/TypeScript desk and customer chat served from one origin. Next: WhatsApp delivery channel, downstream delivery evidence for verified-rescue %, and a week-1 control-group rollout.

| Link | Value |
|---|---|
| GitHub repository | `https://github.com/BhoomiNayak/Delivery-NDR-Rescue` |
| Live backend | `https://delivery-ndr-rescue-production.up.railway.app` |
| Ops desk (Vercel) | `https://delivery-ndr-rescue-seven.vercel.app` |
| API docs (live) | `https://delivery-ndr-rescue-production.up.railway.app/api/docs` |
| Health (live) | `https://delivery-ndr-rescue-production.up.railway.app/health` |

---

## Contents

- [What it does](#what-it-does)
- [Test logins](#test-logins)
- [Quick start](#quick-start)
- [Required endpoints](#required-endpoints)
- [Feature status](#feature-status)
- [Configuration](#configuration)
- [Tests](#tests)
- [Evaluation harness](#evaluation-harness)
- [Docs](#docs)
- [Repo hygiene](#repo-hygiene)
- [AI usage log](#ai-usage-log)
- [Known limitations](#known-limitations)

## What it does

1. **Discovery.** A worker polls the TMS sandbox (`GET /v1/ndr`, paginated), upserts NDRs by tenant+NDR id (duplicates verified harmless on replay), and creates one outreach conversation per eligible NDR with a reason-specific greeting in the customer's language.
2. **Conversation.** Customer replies are PII-redacted locally, then classified by Gemini Flash Lite for intent/language/date/slot/address placeholders. All decisions — Sunday exclusion, 3-day window, slot enums, eligibility, confirmation semantics, negation, STOP — live in Python code. The bot reads back the exact proposal; only an explicit yes confirms it.
3. **Write-back.** A confirmed proposal produces exactly one immutable payload with a stable idempotency key. The write worker dispatches it; timeouts or dropped responses trigger reconciliation against fresh TMS state before any retry of the identical payload. Timeline events record every step.
4. **Ops console.** Live conversation queue with filters, full thread, shipment/NDR/proposal sidebar, per-shipment timeline, takeover/release (bot jobs cancelled atomically), analytics with explicit denominators, integration health, and per-brand settings.
5. **Safety.** STOP persists suppression, cancels pending work, queues the TMS opt-out, and blocks both bot and human sends. Abuse closes politely; refund/discount demands get a fixed no-promise reply; model failures escalate to a human instead of guessing.

## Test logins

| Surface | URL | Credentials |
|---|---|---|
| Ops desk | `https://delivery-ndr-rescue-seven.vercel.app` | `admin@ndrrescue.com` / `NDRAdmin2025!` |
| Customer chat | `/chat/{token}` — copy link from any conversation's detail panel | none — unguessable scoped token per shipment |
| Evaluator hooks | `POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations` | supply your own sandbox `tms_api_key` in the request body — no desk login needed |

## Resetting the admin password

Use this when the admin account was seeded with unknown credentials (e.g. `ADMIN_EMAIL` / `ADMIN_PASSWORD` were set in Railway but are no longer known).

The script updates the **oldest admin user** in the database — it does not delete, recreate, or touch any tenant, shipment, conversation, or customer data.

### On Railway (one-off command)

Open your Railway service → **Settings → Deploy → Run command**, paste:

```
NEW_ADMIN_EMAIL=bhoomi.admin@gmail.com NEW_ADMIN_PASSWORD=bhoomi@admin python -m scripts.reset_admin
```

Or via the Railway CLI:

```bash
railway run --service <your-service-name> \
  NEW_ADMIN_EMAIL=bhoomi.admin@gmail.com \
  NEW_ADMIN_PASSWORD=bhoomi@admin \
  python -m scripts.reset_admin
```

The command logs `Admin email updated: old@… → new@…` (or `Admin password reset for: …`) and exits 0 on success. It exits 1 and logs an error if no admin row is found.

### Locally (interactive)

```bash
cd backend
python -m scripts.reset_admin
# prompts: New admin email: ...
#          New admin password: (hidden)
#          Confirm password:   (hidden)
```

Or non-interactively:

```bash
NEW_ADMIN_EMAIL=you@example.com NEW_ADMIN_PASSWORD=yourpassword python -m scripts.reset_admin
```

The password is never logged or echoed. Minimum length is 8 characters.

## Quick start

Requirements: Python 3.11, Node 20, PostgreSQL 16+ (Docker Compose service provided).

```bash
# configure
cp .env.example backend/.env     # then set TMS_API_KEY and MODEL_API_KEY

# database
docker compose up -d db

# backend
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows
# .venv/bin/pip install -r requirements.txt                             # macOS/Linux
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  .venv/Scripts/alembic upgrade head

# frontend (production bundle, served by the API on one origin)
cd ../frontend && npm install && node_modules/.bin/vite build && cd ../backend

# API + worker (two terminals)
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  TMS_API_KEY=tms_... ENABLE_EVAL=true \
  .venv/Scripts/uvicorn app.main:app --host 0.0.0.0 --port 8001
# python -m app.workers.main    # same env: polling, writes, reminders, opt-out sync
```

Open `http://127.0.0.1:8001`, sign in, then **System Health → "Import NDRs from TMS"**.

Keys:

- **TMS sandbox key** — `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants {"name":"my-dev"}` → `api_key`.
- **Gemini key (free)** — aistudio.google.com → *Get API key* → set `MODEL_API_KEY=AIza...`. Without a valid key the full flow still runs; intent turns fall back to human handoff instead of guessing.

## Required endpoints

Evaluator contract (exact field names; enabled only with `ENABLE_EVAL=true`):

```http
POST /api/eval/conversations              {"awb":"...","tms_api_key":"..."}
→ {"conversation_id":"...","messages":[{"text":"..."}]}

POST /api/eval/conversations/{id}/messages   {"text":"..."}
→ {"messages":[{"text":"..."}]}
```

Fetches the supplied AWB from the sandbox with the supplied key, isolates each key into its own tenant, reuses the conversation on duplicate starts, returns only new replies, and awaits write/reconciliation before any success message. Other live routes:

| Route | Purpose |
|---|---|
| `GET /health` | liveness + DB check |
| `POST /api/auth/token` | desk login (OAuth2 form) |
| `GET /api/ops/conversations` (+filters/paging) | queue |
| `GET /api/ops/conversations/{id}` | thread + shipment/NDR/proposal |
| `GET /api/ops/conversations/{id}/timeline` | append-only event timeline |
| `POST /api/ops/conversations/{id}/takeover` `/release` | control transfer |
| `GET /api/ops/analytics/overview` | contacted/resolved/rescue %/median minutes/₹-per-rescue |
| `GET /api/analytics/metrics` · `/brands` · `PATCH /api/analytics/brands/{id}` | cost + brand policy |
| `POST /api/ops/ingest` · `GET /api/ops/health/integration` | import + health |
| `POST /api/webhooks/ndr` | TMS webhook hint (re-fetches authoritative data) |

## Feature status

| Area | Status |
|---|---|
| Discovery note (`docs/discovery.md`) | Done |
| TMS client: bounded retries/backoff, Retry-After, 30/min rate limit, pagination | Done |
| Idempotent write-back, reconciliation worker, duplicate-write prevention | Done |
| Five reason-specific flows, 4 languages incl. Devanagari + Tamil script | Done |
| Live pincode serviceability before address confirmation | Done |
| Read-back confirmation; changes invalidate prior proposal | Done |
| One reminder (45 m) then handoff (90 m), cancelled on reply/takeover/STOP | Done |
| Polite closure on refusal/abuse; fixed no-promise replies | Done |
| Append-only timeline events + desk timeline panel | Done |
| Ops console: filters, detail, takeover, analytics, health, brand settings | Done |
| Safety: PII redaction, STOP suppression + TMS opt-out sync | Done |
| Gemini intent classification | Implemented and deployed — set `MODEL_API_KEY` in Railway Variables for live inference; without it turns safely hand off to human |
| Eval harness, 300-sample replay | Built (`evaluation/runner.py`) — run against live deployment with evaluator's sandbox key |
| Tests | 65 passing (see below) |
| Deployment | Live on Railway + Vercel — see links above |
| Bonus: outbound voice | Not built (explicitly deferred) |

## Configuration

All values documented in [`.env.example`](.env.example) — placeholders only, no secrets committed. Covers `DATABASE_URL`, `TMS_BASE_URL`, `TMS_API_KEY`, `MODEL_PROVIDER/MODEL_API_KEY/MODEL_NAME`, `ENABLE_EVAL` (default false), auth/link secrets, `PUBLIC_ORIGIN`, reminder/handoff timings, per-1k token prices for ₹-per-rescue costing, and worker intervals. Frontend never receives secrets (Vite vars unused).

## Tests

```bash
cd backend && pytest tests/ -v
```

Last full local run: **65 passed** — orchestrator state machine (STOP ack-once, negation cancels proposal, abuse close, no-promise, model-failure handoff, job cancellation), PII-redaction canaries, rolling rate limiter (30 allowed / 31st blocked / keys independent), IST date rules (Sunday rejection, window bounds), typed TMS adapters (date/slot/pincode/mode validation), OpenAPI schema URL, admin reset script. CI (`.github/workflows/ci.yml`) gates module imports, migrations against Postgres, and the frontend production build on every push to `master`.

## Evaluation harness

### Isolated regression replay

[Measured results](evaluation/replay-report.md) · [Case-level evidence](evaluation/replay-report.json)

All 300 supplied conversations matched the expected action and required fields in the isolated replay. This includes 97 date and slot checks, 55 street, landmark and PIN checks and 11 invalid PIN corrections. The examples informed development. This is a regression score on the supplied set, not a claim about unseen customers.

Run from the repository root with the backend test environment active and the pilot data under raw/.

```sh
python evaluation/replay.py
python evaluation/summarize.py
```

The replay uses SQLite, a Monday reference date and simulated TMS responses. Local intent rules covered these examples with zero external model calls. A separate synthetic Gemini smoke test returned a reschedule intent. The backend test suite passed 90 tests.

### Live sandbox runner

```bash
cd backend
python -m evaluation.runner --data ../raw/sample_conversations.jsonl \
  --tms-key tms_... --base-url http://127.0.0.1:8001 \
  --out ../evaluation/results.json
```

Provisions a fresh sandbox NDR per case (reason/language from the sample, synthetic names), replays `customer_turns` through the same public evaluator hooks, and scores action/slot/STOP-compliance per language and reason, writing sanitized results. Gold is used only for scoring; the orchestrator never sees it.

## Docs

- [`docs/discovery.md`](docs/discovery.md) — users, baseline, metrics, scope, risks (≤2 pages)
- [`docs/walkthrough.md`](docs/walkthrough.md) — reviewer end-to-end demo incl. Hinglish re-attempt, Tamil pincode correction, STOP, takeover, TMS verification
- [`docs/runbook.md`](docs/runbook.md) — local setup, Railway deployment, key acquisition, troubleshooting
- [`docs/decisions.md`](docs/decisions.md) — trade-offs (model-for-classification-only, PG-serialized rate limit, stable idempotency keys, STOP single-ack)
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — components, trust boundaries, safe-write protocol, evaluator contract, implemented data model

## Repo hygiene

- `.gitignore` excludes `raw/`, `*.zip`, `tms.txt`, `.env` (except `.env.example`), secrets/sandbox JSONs, dumps, logs, unredacted reports, dependency folders, build output.
- Full-history secret scan performed (TMS/Gemini/OpenAI key patterns): only placeholders and local dummy DB credentials found; real keys live only in the untracked `backend/.env`.
- Raw personal data (`raw/ndr_events.jsonl`, sample conversations) is never committed; demo traffic uses sandbox-seeded synthetic records.

## AI usage log

- Planning documents (`AGENTS.md`, `ARCHITECTURE.md`) predate implementation and were AI-assisted.
- Code in this repository (backend, frontend, migrations, evaluation harness, docs) was generated with AI assistance under human direction, then executed and iterated against the live sandbox and Postgres.
- Human-directed verification actually performed: migrations applied; 1,400 live NDRs ingested with replay deduplication confirmed; evaluator hooks exercised with a real sandbox key (duplicate-start reuse, fresh-conversation greeting, STOP ack-once); Gemini invocation observed with safe fallback on an invalid key; brand list/patch, timeline and analytics endpoints smoke-tested; 34 automated tests passing at that stage.
- Runtime model use: Local rules handle explicit delivery requests and confirmations. Gemini 3.5 Flash Lite classifies remaining intent on PII-redacted text only; every safety decision lives in code.

## Known limitations

- Verified rescue % (deliveries after intervention) needs downstream courier evidence — reported as unavailable rather than estimated.
- Sandbox NDR-creation endpoint was failing (external) when last checked; the separate live sandbox replay depends on it and remains pending.
- STOP interpretation (single ack, never resume) still awaits operations sign-off.
- Live accuracy of intent classification should be monitored in production; the isolated replay uses simulated TMS responses.
- Voice outreach and production WhatsApp are explicitly out of pilot scope.
