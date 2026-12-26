# Runbook — Dellivery NDR Rescue

## Local development

```bash
# Start postgres
docker compose up -d db

# Backend
cd backend
cp ../.env.example .env          # fill TMS_API_KEY and MODEL_API_KEY
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue .venv/Scripts/alembic upgrade head
# Start API
DATABASE_URL=... TMS_API_KEY=... ENABLE_EVAL=true .venv/Scripts/uvicorn app.main:app --port 8001
# Start worker (separate terminal)
DATABASE_URL=... TMS_API_KEY=... python -m app.workers.main

# Frontend
cd frontend && npm install && npm run build   # production build (served by API)
# OR for hot reload dev mode:
npm run dev    # proxies /api to localhost:8001
```

## Railway deployment

The live deployment uses the `Dockerfile` at the repo root which builds the frontend and backend into a single image.

1. Connect your GitHub repo to Railway — it detects the `Dockerfile` automatically.
2. Attach a PostgreSQL plugin; Railway injects `DATABASE_URL` automatically.
3. Set these environment variables in Railway → Variables:

| Variable | Value |
|---|---|
| `ADMIN_EMAIL` | `admin@ndrrescue.com` |
| `ADMIN_PASSWORD` | `NDRAdmin2025!` |
| `TMS_API_KEY` | your sandbox key (`tms_...`) |
| `MODEL_API_KEY` | your Gemini key (`AIza...`) |
| `SECRET_KEY` | random 32+ byte hex string |
| `CUSTOMER_LINK_SECRET` | random 32+ byte hex string |
| `PUBLIC_ORIGIN` | your Railway public URL |
| `ENABLE_EVAL` | `true` |

4. Click **Deploy**. Railway builds the Docker image, runs `alembic upgrade head`, starts the app on `$PORT`, and on first boot seeds the admin user and creates conversations for all pending NDRs automatically.
5. The Vercel frontend is deployed separately from the `frontend/` directory. `frontend/vercel.json` rewrites all `/api/*` requests to the Railway backend URL.

## Getting a Gemini API key (free)

1. Go to https://aistudio.google.com/
2. Click "Get API key" → Create API key in a new project
3. Copy the key (starts with `AIza`)
4. Set `MODEL_API_KEY=AIza...` in `backend/.env`
5. Restart the API server

Free tier: 15 requests/min, 1 million tokens/day on `gemini-3.5-flash-lite` — sufficient for the pilot.

## Sandbox setup

```bash
curl -s -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \
  -H 'Content-Type: application/json' \
  -d '{"name":"my-dev-tenant"}' | python -m json.tool
# → {"tenant_id":"...","api_key":"tms_...","ndr_events":2000}
# Set that api_key as TMS_API_KEY
```

## Ingesting NDRs

Via desk UI: Health page → "Import NDRs from TMS"  
Via API: `POST /api/ops/ingest` (requires desk JWT)  
Via worker: Runs automatically every ~60 s

## Triggering a test conversation (eval)

```bash
curl -s -X POST http://localhost:8001/api/eval/conversations \
  -H 'Content-Type: application/json' \
  -d '{"awb":"YOUR_AWB","tms_api_key":"tms_yourkey"}' | python -m json.tool
```

Requires `ENABLE_EVAL=true`. Use a sandbox AWB from `/v1/ndr`.

## Human takeover flow

1. Open a conversation in the desk
2. Click "Take over" — bot jobs (reminder, handoff) are cancelled immediately
3. Reply directly in the message box
4. Click "Release to bot" to hand back control

STOP: If the customer sends STOP at any point, the conversation moves to `opted_out`, all pending jobs cancel, a TMS opt-out sync queues immediately. No further messages sent.

## Wrong action recovery

1. Check TMS state: `GET /v1/shipments/{awb}` with the sandbox key
2. If the action was applied incorrectly, correct via TMS directly
3. Add a note in the conversation via the desk reply box
4. File a regression test for the scenario

## Common issues

| Symptom | Likely cause | Fix |
|---|---|---|
| Login fails with 401 | Wrong password or stale token | Re-login; check `SECRET_KEY` env var |
| Bot always handoffs | `MODEL_API_KEY` not set | Add Gemini key to `.env` |
| Ingestion stops at 26 pages | Rate limit hit (30/min) | Wait 60 s; next ingest resumes |
| TMS 500 errors | Sandbox is flaky (documented) | Automatic retry handles this |
| Duplicate job error | Unique constraint on purpose+episode | Idempotent — safe to ignore |
