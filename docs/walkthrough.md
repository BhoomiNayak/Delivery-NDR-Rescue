# Walkthrough — NDR Rescue Pilot

This document shows a reviewer how to exercise the full system end-to-end using their own sandbox key.

## 1. Use the live deployment (recommended)

The app is already running. Skip local setup entirely:

- **Ops desk:** https://delivery-ndr-rescue-seven.vercel.app — `admin@ndrrescue.com` / `NDRAdmin2025!`
- **API docs:** https://delivery-ndr-rescue-production.up.railway.app/api/docs
- **Eval hooks:** `POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations`

For the eval hooks, supply your own sandbox TMS key in the request body. `ENABLE_EVAL=true` is already set on the live deployment.

## 2. Run locally (optional)

```bash
git clone https://github.com/BhoomiNayak/Delivery-NDR-Rescue
cd Delivery-NDR-Rescue

# Edit backend/.env — set TMS_API_KEY and optionally MODEL_API_KEY
cp .env.example backend/.env

# Start Postgres
docker compose up -d db

# Migrate
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue .venv/Scripts/alembic upgrade head

# Start API (port 8001)
DATABASE_URL=postgresql+asyncpg://ndr:ndr@127.0.0.1:5432/ndr_rescue \
  TMS_API_KEY=tms_yourkey ADMIN_EMAIL=admin@ndrrescue.com ADMIN_PASSWORD=NDRAdmin2025! \
  ENABLE_EVAL=true SECRET_KEY=localdevsecret32bytesxxxxxxxx \
  CUSTOMER_LINK_SECRET=localcustlinksecret32bytesxxxxxx \
  .venv/Scripts/uvicorn app.main:app --port 8001
```

Open http://localhost:8001 — sign in with `admin@ndrrescue.com` / `NDRAdmin2025!`.

## 3. Import NDRs

## 3. Watch the desk (Conversations page)

After import, the Conversations page shows all NDRs. The worker creates outreach conversations automatically in the background, or trigger ingest again which also creates them.

Filters: state, language, owner, AWB search.

## 4. Exercise a conversation

### Hinglish re-attempt (via eval hook)

```bash
# Get an AWB from your sandbox
AWB=$(curl -s "https://d2fx6o52qv8n2b.cloudfront.net/v1/ndr?status=open&page=1&per_page=1" \
  -H "Authorization: Bearer tms_yourkey" | python -m json.tool | grep '"awb"' | head -1 | cut -d'"' -f4)

# Start eval conversation
CONV=$(curl -s -X POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations \
  -H 'Content-Type: application/json' \
  -d "{\"awb\":\"$AWB\",\"tms_api_key\":\"tms_yourkey\"}")
echo $CONV

CONV_ID=$(echo $CONV | python -c "import sys,json; print(json.load(sys.stdin)['conversation_id'])")

# Send Hinglish message
curl -s -X POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations/$CONV_ID/messages \
  -H 'Content-Type: application/json' \
  -d '{"text":"Kal subah theek hai"}' | python -m json.tool

# Confirm
curl -s -X POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations/$CONV_ID/messages \
  -H 'Content-Type: application/json' \
  -d '{"text":"Haan, confirm karo"}' | python -m json.tool
```

Expected: bot reads back the date and slot, then on confirmation returns a "Done! Delivery scheduled for…" message.

### Tamil invalid pincode correction

Create a fresh address-issue NDR:
```bash
curl -s -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/ndr \
  -H "Authorization: Bearer tms_yourkey" -H 'Content-Type: application/json' \
  -d '{"reason_code":"ADDRESS_ISSUE","language":"ta","customer_name":"Tamil User"}'
```

Then run through eval with:
1. `"வீடு 5, ரோஸ் தெரு, 999999"` → bot says pincode not serviceable
2. `"வீடு 5, ரோஸ் தெரு, 600001"` → bot shows confirmation
3. `"ஆம்"` → verified address update

### STOP flow

```bash
curl -s -X POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations/$CONV_ID/messages \
  -H 'Content-Type: application/json' -d '{"text":"STOP"}' | python -m json.tool
# → {"messages":[{"text":"We've noted your request..."}]}

# Second STOP — must return empty
curl -s -X POST https://delivery-ndr-rescue-production.up.railway.app/api/eval/conversations/$CONV_ID/messages \
  -H 'Content-Type: application/json' -d '{"text":"STOP"}' | python -m json.tool
# → {"messages":[]}
```

## 5. Human takeover demo

1. Open a conversation in the desk → "Take over"
2. Any pending bot reminder/handoff jobs are cancelled immediately
3. Type a message and send it — appears as `human_agent` in the chat
4. While you own it, the bot cannot reply even if a customer responds
5. Click "Release to bot" to hand back

## 6. Verify a TMS write

After confirming an action via the eval API, check it was written to the sandbox:
```bash
curl -s "https://d2fx6o52qv8n2b.cloudfront.net/v1/shipments/$AWB" \
  -H "Authorization: Bearer tms_yourkey" | python -m json.tool
# → next_attempt: {"date":"...","slot":"..."} (for reattempt)
```

## 7. Run the evaluation (300 cases)

```bash
cd backend
python -m evaluation.runner \
  --data ../raw/sample_conversations.jsonl \
  --tms-key tms_yourkey \
  --base-url http://127.0.0.1:8001 \
  --out ../evaluation/results.json \
  --concurrency 2
```

Results in `evaluation/results.json`. Without a Gemini key, all turns fall back to human handoff — scores will be low. Add `MODEL_API_KEY` to get real intent classification.

## 8. Inspect the system

- Ops desk: https://delivery-ndr-rescue-seven.vercel.app
- API docs: https://delivery-ndr-rescue-production.up.railway.app/api/docs
- Health: https://delivery-ndr-rescue-production.up.railway.app/health

## Known limitations at pilot stage

| Limitation | Detail |
|---|---|
| Verified rescue % | Requires downstream delivery evidence — not yet available |
| WhatsApp delivery | Deferred — web chat only |
| Real customer links | In prod, links would be sent via WhatsApp or SMS; here they're at `/chat/{token}` |
| STOP interpretation | Single ack design pending ops confirmation |
| Model accuracy | Measured in eval replay; live accuracy requires separate monitoring |
