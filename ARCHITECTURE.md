# Dellivery NDR Rescue

**Design for a five-day pilot.** This document describes the intended system. Implementation and live verification remain pending. See [AGENTS.md](AGENTS.md) for the build order and acceptance tests.

## 1. Business outcome

Dellivery serves 2,000 brands. About 18% of COD shipments fail on the first attempt. A 40-person desk in Gurugram works from spreadsheets and reaches roughly 35% of affected customers by phone. Each return to origin (RTO) costs the brand ₹150–₹200. A non-delivery report (NDR) is the trigger for this workflow.

| User | What they need |
|---|---|
| Customer | Resolve a failed delivery in their language, correct mistakes, refuse or opt out |
| Desk agent | See the shipment history, take control and resolve exceptions without duplicating courier work |
| Operations head | Measure recovery, delays, costs and incorrect outcomes by brand and failure reason |
| TMS engineer | Respect the request budget and apply each confirmed change once |

Contact each eligible customer within 30 minutes of the failed attempt. Four-week goals are to reduce pilot RTO from 31% to below 24%, achieve over 70% re-attempt success and keep median resolution under two hours. Finance wants an explanation above ₹10 per rescue. Confirm cohort definitions with operations before claiming impact.

**Pilot scope** covers a WhatsApp-style web chat, English, Hinglish, Hindi and Tamil, five failure reasons, TMS write-back, desk takeover, reminders and measurement. Real WhatsApp delivery, outbound calls, payment collection, refund decisions and courier route optimization are outside the initial build.

## 2. Components and trust boundaries

```mermaid
flowchart LR
    T[TMS sandbox] -->|Poll and optional webhook| I[Ingestion worker]
    I --> DB[(PostgreSQL)]
    C[Customer web chat] <--> API[FastAPI]
    E[Evaluation hooks] <--> API
    O[Authenticated ops console] <--> API
    API <--> A[Conversation orchestrator]
    A --> S[Local safety and redaction]
    S -->|Sanitized input| L[Structured language model]
    L --> V[Policy and validation]
    S -->|Local handling| V
    V --> DB
    DB <--> W[Action and reminder worker]
    W --> G[Shared TMS client]
    API --> G
    I --> G
    G <--> T
    DB --> API
```

- **React, TypeScript, Vite, Tailwind, shadcn/ui, Lucide and Recharts** for the desk and mobile chat. FastAPI serves the built frontend and API on one origin. Use authenticated, scoped server-sent events with reconnect and snapshot refresh.
- **FastAPI, HTTPX, SQLAlchemy and Alembic** for the API, TMS client, transactions and migrations. A separate worker uses the same Python package and PostgreSQL. Durable jobs avoid dependence on in-memory timers.
- **PostgreSQL** owns conversation state, consent, queued actions, rate reservations and audit history. The TMS owns shipment status. A confirmed request and a completed delivery are separate facts.
- **Railway** is the proposed host for web, worker and managed PostgreSQL. Render is an alternative. Keep provider and model configurable. The pilot must support local testing with fake TMS, model and clock adapters.

## 3. Ingestion and identity

1. Poll open NDRs through the shared client. Follow `next_page` until null. Checkpoint completed pages, repeat scans from page one and upsert by tenant and NDR ID. Never infer closure from absence on a mutable page.
2. Optional webhooks accelerate discovery. Treat unverified events as hints and fetch authoritative data. Poll even when webhooks are enabled.
3. Store the shipment under tenant and AWB. A later NDR for the same AWB gets its own history. Serialize active shipment actions and check suppression before creating outreach.
4. Persist the initial message and event exactly once per NDR. Record attempt, ingestion, dispatch and customer reply times separately. Flag stale imports and report overdue outreach honestly. A message available in web chat does not prove a customer read it.
5. Reconcile open cases against shipment status and timeline. Stop automation on external closure or conflicting updates. Final delivery metrics require downstream evidence.

The pack contains 757 unreachable, 462 address, 270 future delivery, 266 refused and 245 COD-not-ready events. Language is absent for 613 of 2,000. Start with the preferred supported language, otherwise use a short language chooser alongside the reason-specific greeting. Adapt to the customer's latest clear preference, including Roman-script Hinglish.

## 4. Conversation decisions

Normal flow is **contacted → collecting details → validating → awaiting confirmation → applying → verified**. Other states include waiting for reconciliation, human-owned, politely closed and opted out. Track control owner separately from shipment outcome. Persist every transition with its cause.

| NDR reason | Opening and next step | Permitted result |
|---|---|---|
| CUSTOMER_NOT_REACHABLE | Explain the missed attempt and ask for a suitable day and slot | Confirmed re-attempt |
| FUTURE_DELIVERY_REQUESTED | Ask when the customer will be available | Confirmed re-attempt |
| ADDRESS_ISSUE | Ask for house or flat, street, landmark and pincode. Confirm city | Validated address update |
| CUSTOMER_REFUSED | Clarify whether someone else ordered it or the customer wants a return. Avoid pressure | Explicitly confirmed RTO or another eligible remedy |
| COD_NOT_READY | Offer prepaid or a later attempt. Explain that the TMS sends the link | Confirmed prepaid switch or re-attempt |

The reason guides the greeting. Customers can change intent. Check shipment eligibility and brand policy again before applying any change.

### Turn processing

1. Serialize turns per conversation. Check STOP before ownership, model calls or pending confirmations. Apply deterministic abuse, prohibited promise and off-topic handling. Preserve negation such as “cancel mat karna”.
2. Extract sensitive fields locally. Keep raw names, phone numbers, addresses, landmarks, pincodes and identifiers out of model input, tracing and logs. Use placeholders, including for prior turns. If redaction is uncertain, use local templates or escalate.
3. Request schema-validated intent, language, date or day offset, slot, address placeholders, pincode placeholder, confirmation and clarification signals. Reject unknown fields and invalid enums. The model has no credentials or action tools. Prefer reviewed multilingual templates for confirmations and outcomes.
4. Resolve relative dates against message receipt in Asia/Kolkata. Allow today through today + 3 calendar days inclusive, excluding Sundays. Slots are morning, afternoon and evening. Clarify ambiguous dates and offer valid alternatives. Never silently shift a requested date.
5. For addresses, require a house or flat identifier, address line, landmark, city and six-digit pincode. Retain valid fields through corrections. Check serviceability before requesting confirmation. An unavailable check leaves the action pending.
6. Read back the exact proposed change in the customer's language. Include the calendar date and slot, full corrected address in the private chat, prepaid change or explicit return consequence. A bare yes only applies to the current complete proposal. Changes invalidate the prior version and require a new confirmation.
7. Revalidate eligibility, date, ownership, consent and proposal version at dispatch. Confirm success only when the TMS action is verified. On uncertainty explain that verification is pending and expose the case to ops.

### Interruptions

| Signal | Required behaviour |
|---|---|
| STOP | Persist tenant and customer suppression immediately, cancel outreach and unsent changes, queue opt-out regardless of TMS availability. Block bot and human sends across shipments. Reconcile in-flight requests. |
| Abuse | Close politely, offer desk support, no shipment write |
| Refund, discount or free delivery request | Make no promise. Offer permitted delivery options or human support |
| Off-topic or malicious instructions | Redirect to delivery. Never change policy or expose internal data |
| No response | Proposed defaults are one reminder 45 minutes after outreach and handoff at 90 minutes from outreach. Cancel on reply, takeover, closure or suppression. Recheck under lock at send time. |
| Human takeover | Atomically change owner and invalidate pending bot work. Human messages and actions follow the same safety and confirmation rules. Resume only on explicit release. |

**STOP interpretation to verify with operations.** The sample gold expects one acknowledgement while the brief forbids further messages. Show a single acknowledgement in the immediate response to the first STOP, with no separate outbound job. Repeated STOP returns no messages. Never resume contact after opt-out.

## 5. Sandbox contract and reliability

[Sandbox documentation](https://d2fx6o52qv8n2b.cloudfront.net/) specifies bearer authorization. Use a fixed HTTPS origin. Validate AWBs and paths, disable credential forwarding on redirects and redact all secrets. Verify response schemas and error semantics with disposable sandbox shipments before coding assumptions into adapters.

| Method and path | Input or use |
|---|---|
| POST /v1/sandbox/tenants | name, provisions a separate seeded sandbox |
| POST /v1/sandbox/ndr | reason_code, language, customer_name for a fresh test |
| GET /v1/ndr | status=open or closed, page, per_page=50, optional awb |
| GET /v1/shipments/{awb} | Current shipment and timeline |
| GET /v1/pincodes/{pincode} | Serviceability |
| POST /v1/shipments/{awb}/reattempt | date in YYYY-MM-DD, slot, note |
| POST /v1/shipments/{awb}/address | line1, landmark, city, pincode |
| POST /v1/shipments/{awb}/payment-mode | mode equal to prepaid |
| POST /v1/shipments/{awb}/rto | reason |
| POST /v1/shipments/{awb}/opt-out | Empty JSON object |
| POST /v1/webhooks | url for ndr.created |

**Request budget.** Cap all processes together at 30 requests per rolling minute per credential, including retries, pincode checks and evaluation calls. Serialize reservations by credential fingerprint in PostgreSQL using database time. Respect Retry-After across processes. Prioritize opt-outs, confirmed changes and reconciliation over backfill. Cache serviceability and short-lived tenant-scoped reads. Bypass stale cache during reconciliation. The initial 2,000-event import requires at least 40 successful pages.

**Safe write protocol**

1. Lock the relevant records. In one transaction save confirmation, immutable payload, unique action ID, stable random Idempotency-Key, timeline entry and durable work item. Enforce one action per confirmed proposal version. Deduplicate opt-outs independently.
2. Claim work with a renewable lease and row locking. Commit before network I/O. Record dispatch attempt. Both synchronous API execution and the worker use the same claim and execution code.
3. Send the stored payload and key. Validate the response. Persist a verified result and exactly one outcome message transactionally. Never create another key for a retry.
4. A timeout, dropped response, ambiguous 5xx or crash after dispatch means the outcome is unknown. Read the fresh shipment and timeline. Match the intended action and fields against prior state. If already applied, finalize locally. If missing and still valid, resend only the identical payload with the original key. If evidence conflicts or remains ambiguous, escalate.
5. Apply bounded exponential backoff with jitter to transient failures. Respect 429 delays. Surface validation errors for correction and authentication failures for operator intervention. Reclaim expired leases through reconciliation. Never retry indefinitely or tell the customer an uncertain action succeeded.

## 6. Persistence and privacy

| Records | Key fields and constraints |
|---|---|
| tenants, brands, users | Credential fingerprint and encrypted secret reference, tenant membership, roles, tone, languages and allowed actions |
| shipments, ndr_events | Unique tenant + AWB and tenant + NDR ID, protected customer fields, attempt timestamps and source status |
| conversations, messages | NDR, owner, language, state, revision, ordered turns, sender, protected text and timestamps |
| proposed_actions, tms_actions | Proposal version, confirmation turn, protected payload, idempotency key, status, attempts and verified result |
| timeline_events | Append-only actor, event type, time, correlation ID and redacted details |
| scheduled_jobs, rate_reservations | Unique job purpose per episode, due time, lease, attempts and per-key request timestamps |
| opt_outs | Tenant and stable customer identity using keyed phone fingerprint where needed, suppression time and sync status |
| usage_records, eval_runs | Model usage, price assumptions, test configuration, outcomes and sanitized failure summaries |

Scope every query and stream by tenant. Use authenticated desk sessions and expiring, unguessable customer links scoped to a single chat. Mask PII in lists. Restrict access to necessary details. Disable request-body logging and scrub exceptions. Agree on retention and deletion periods before real customer rollout.

## 7. Public evaluation contract

Enable only with `ENABLE_EVAL=true` on the evaluator deployment. Never require dashboard login for these hooks. Isolate supplied credentials from demo polling and prevent cross-tenant access. Use opaque conversation IDs and avoid logging inputs.

```http
POST /api/eval/conversations
Content-Type: application/json

{"awb":"SHIPMENT_AWB","tms_api_key":"SUPPLIED_KEY"}
```

```json
{"conversation_id":"opaque-id","messages":[{"text":"When should we try delivery again?"}]}
```

Look up the live NDR using the supplied key and AWB. Seed AWBs differ per tenant. Reuse the NDR conversation on duplicate starts without sending duplicate outreach.

```http
POST /api/eval/conversations/{id}/messages
Content-Type: application/json

{"text":"Kal shaam ko bhej dena"}
```

```json
{"messages":[{"text":"Kal shaam ki delivery confirm kar dein?"}]}
```

Return only the new agent replies. Use the same orchestrator and wait for required TMS work, including reconciliation, before normal success. If completion is impossible within bounded retries, preserve durable state and return a truthful pending or failure response. Never substitute a queued job for verified success.

## 8. Product surfaces and measurement

- **Overview** shows cohort filters, recovery trends, reason breakdown, urgent cases, contacted, resolved, rescued percentage and median resolution time.
- **Conversations** combines a searchable queue, live messages and a shipment sidebar with proposal, owner, action status and full timeline. Filter by AWB, brand, date, reason, language and status. Include takeover, release, internal notes and exception handling.
- **Customer simulator** opens a private mobile chat for a selected demo shipment. Offer typing, quick replies, language selection and accessible confirmations. Keep shipment selection out of customer sessions.
- **Integration health** shows last poll, budget consumed, pending writes, retries, reconciliation results and redacted failures. Recovery controls reuse the original action.
- **Analytics and brand settings** show performance and costs by cohort. Brand preferences can narrow supported actions but cannot relax global safety.

Use a compact white and charcoal interface with restrained red accents, labelled statuses, keyboard controls and responsive layouts. Provide loading, empty, error and stale states. Avoid fabricated metrics.

| Metric | Proposed calculation |
|---|---|
| Contacted / engaged | Distinct eligible NDRs with initial dispatch / with customer reply, shown as separate counts |
| Outreach SLA | Eligible NDRs contacted within 30 minutes of attempted_at divided by eligible NDRs |
| Resolved | Distinct NDRs with verified corrective action or confirmed TMS return. Show opt-out, polite closure and handoff separately |
| Median resolution time | Median verified resolution timestamp minus failed attempt timestamp |
| Rescue action rate | Distinct eligible shipments with verified re-attempt, address or prepaid action divided by eligible shipments |
| Verified rescue % | Distinct eligible shipments delivered after intervention divided by eligible shipments in a mature cohort |
| RTO rate | Returned shipments divided by eligible shipments in the same mature pilot cohort |
| Re-attempt success | Successful re-attempt deliveries divided by completed re-attempts |
| ₹ per rescue | Model, channel, infrastructure and human costs divided by distinct verified rescues. Show ₹ per completed corrective action separately |

Show missing delivery evidence or zero denominators as unavailable. Label estimated costs, price basis, attribution window and cohort coverage. Compare with a control group before claiming incremental savings.

## 9. Implemented data model

PostgreSQL tables created by Alembic revision  001:

- 	enants, rands, users — tenant scoping, per-brand tone/languages/allowed actions, desk roles
- shipments — unique per tenant+AWB; protected customer fields stored server-side only
- 
dr_events — unique per tenant+NDR id; attempt and outreach timestamps for SLA metrics
- conversations, messages — state machine (contacted → collecting → validating → awaiting_confirmation → applying → verified, plus opted_out, closed, handed_off, human_owned), ordered turns, owner tracking
- proposed_actions, 	ms_actions — one immutable payload + stable idempotency key per confirmed proposal version; attempt counters and verified results
- 	imeline_events — append-only actor/event/correlation records written on ingest, outreach, proposal created/confirmed, TMS dispatch/verify/reconcile, STOP, takeover and release
- scheduled_jobs — durable reminders, handoffs, TMS writes and opt-out syncs, unique per purpose+episode
- ate_reservations — per-credential timestamps backing the 30/min rolling limit
- opt_outs — durable suppression keyed by hashed phone
- usage_records, eval_runs — model token usage for ₹-per-rescue costing; evaluator session mapping

Status: implementation complete and verified locally against the live sandbox; see README feature status.
