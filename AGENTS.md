# Building Dellivery NDR Rescue

This is the root handoff for coding agents. Read [ARCHITECTURE.md](ARCHITECTURE.md) before implementation. The user requested planning documents first. Begin implementation when asked to build. Preserve existing work and check the actual workspace before making changes.

## Mission and priorities

Ship a working five-day pilot that recovers failed deliveries through multilingual web chat, records confirmed outcomes in the hosted TMS and gives the desk live control. Prioritize correct shipment changes and safety over additional features.

| Priority | Deliverables |
|---|---|
| P0 | Discovery, reliable TMS client, five conversation flows, exact evaluator API, timeline, live desk, human takeover, metrics, STOP, PII protection, reminders, deployment and tests |
| P1 | All 300 evaluation conversations, cost per rescue, per-brand policy, integration health and walkthrough evidence |
| Defer | Outbound voice and production WhatsApp integration until core tests pass and the user requests them |

Native Hindi and Tamil scripts and live pincode checks belong in the core build. The scoring weights are discovery 10, integration 15, agent 20, write-back 15, operations 15, safety 10 and engineering 15.

## Start here

1. Inspect existing files and Git status. The planning handoff contains no application scaffold. Never overwrite unrelated changes. Keep this file current as commands and paths become real.
2. Read local `raw/client_brief.md`, `raw/kickoff_transcript.md` and `raw/README.md`. Inspect `raw/ndr_events.jsonl` and `raw/sample_conversations.jsonl` locally. A fresh clone can obtain these from the [pilot pack](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797841775583-dellivery_pack_v1.1.zip). Avoid printing raw personal details.
3. Check the [live TMS docs](https://d2fx6o52qv8n2b.cloudfront.net/). The local `tms.txt` is a snapshot. A development tenant was provisioned during planning. On the original Windows machine its JSON is under `%LOCALAPPDATA%\DelliveryRescue\sandbox-*.json`. Load the intended key privately. If unavailable, provision a separate sandbox via POST /v1/sandbox/tenants with a name. Never use evaluator credentials for development.
4. Before staging anything, create a .gitignore covering raw/, *.zip, tms.txt, .env files except .env.example, secrets, database dumps, local logs, unredacted reports, dependency folders and build output. Check staged paths and contents explicitly. Commit only sanitized examples. Create the required public GitHub repository after brief unlock as part of the authorized build.
5. Verify actual sandbox response shapes with a disposable NDR. Document identifiers, dates, timeline changes, serviceability responses and errors. The planning pass verified the docs and tenant creation only. Do not assume other response formats.

## Suggested layout

```text
backend/
  app/
    api/                  # chat, ops, analytics, health, eval
    agent/                # orchestrator, schemas, state transitions, localized templates
    integrations/tms/     # HTTP client, budget, retries, reconciliation
    safety/               # suppression, redaction, outbound policy
    models/               # SQLAlchemy models and persistence
    workers/              # polling, reminders, write recovery
    main.py
  migrations/
  tests/
frontend/
  src/{components,features,pages,services}/
evaluation/               # runner, synthetic scenarios, sanitized reports
docs/                     # discovery.md, decisions.md, runbook.md, walkthrough.md
.github/workflows/
.env.example
docker-compose.yml
Dockerfile
README.md
```

Use FastAPI, HTTPX, SQLAlchemy, Alembic, PostgreSQL, React, TypeScript and Vite. Use a single backend domain serving the production frontend, plus a worker. Prefer Railway for deployment. Keep dependencies pinned and migrations reproducible. Use PostgreSQL in concurrency tests.

Document configuration in .env.example with placeholders only. Cover DATABASE_URL, TMS_BASE_URL, TMS_API_KEY, ENABLE_EVAL (default false), model provider/key/model, authentication and encryption secrets, public origin, timing defaults and cost assumptions. Never put secrets in Vite variables. Exclude request bodies, headers, raw exception payloads and chat text from telemetry.

## Five-day execution checklist

### Day 1 — Discovery and a working vertical slice

- [ ] Write `docs/discovery.md` in at most two pages. Include users, spreadsheet workflow, baseline, four-week goals, definitions, scope, exclusions, risks and unresolved assumptions.
- [ ] Set up the public repository safely, environment template, migrations, local startup, health checks and CI.
- [ ] Verify live schemas, implement tenant-scoped reads and paginated import with checkpoints and deduplication.
- [ ] Display imported shipment data in a minimal authenticated desk view. Check repeated scans produce no duplicate NDRs.

**Exit test** A clean environment can start the app, migrate PostgreSQL and show a sandbox shipment. Replaying its ingestion leaves a single record.

### Day 2 — Make writes safe

- [ ] Build one shared per-key rolling budget for every TMS request. Include retries and background work. Respect Retry-After and implement bounded backoff with jitter.
- [ ] Implement serviceability, re-attempt, address, prepaid, RTO and opt-out adapters with typed request and response validation.
- [ ] Save confirmation and the immutable action in one transaction. Add unique constraints, durable leases, stable Idempotency-Key reuse and fresh-state reconciliation. Record redacted timeline events.
- [ ] Simulate a TMS that commits a change and drops the response. Repeat with worker restart and simultaneous confirmations.

**Exit test** Each confirmed proposal produces one TMS effect. No lost response, retry, duplicate confirmation or restart creates a second booking.

### Day 3 — Customer flow and evaluator deployment

- [ ] Implement all five greetings and structured outcomes. Handle English, Hinglish, Hindi and Tamil, language changes, incomplete details, corrections, negation and clarification.
- [ ] Keep decisions in code. Use structured model output only after local redaction. Include deterministic handling for STOP, abuse, off-topic requests, unsupported promises and model failure.
- [ ] Build the mobile web chat with free text, language selection, quick replies and read-back confirmations. Keep the demo shipment picker separate.
- [ ] Implement the exact evaluator contract below. Deploy the web app, worker and database. Run a live disposable shipment from start to verified write.

**Exit test** Both public hooks work using a separately supplied sandbox key. The customer chat uses the same engine. A confirming reply waits for TMS completion.

### Day 4 — Desk workflow

- [ ] Build live overview, searchable and filterable conversation queue, shipment timeline, ownership, manual replies, release and escalation handling.
- [ ] Schedule one durable reminder and one handoff. Proposed defaults are 45 and 90 minutes from initial outreach. Make both configurable. Use a fake clock in tests.
- [ ] Show contacted, resolved, rescued percentage and resolution time with explicit denominators. Separate successful actions from verified deliveries. Add integration health, cost estimates and brand configuration.
- [ ] Verify access control, tenant separation, reconnects, responsive layouts and empty, delayed and error states.

**Exit test** An operator takes over while an AI response is pending. No late bot reply or reminder appears. STOP blocks future messages from both senders.

### Day 5 — Evidence and release

- [ ] Run the full 300-case replay and independent regression suite. Fix failures and rerun. Save sanitized results with actual counts, model version, clock assumptions and known limitations.
- [ ] Smoke-test fresh setup, migrations, frontend production build, deployed hooks and sandbox timeline. Inspect public Git history and build artifacts for secrets and personal data.
- [ ] Finish README, deployment instructions, runbook, architecture updates and walkthrough. Include exact tested commands, public repository and deployment URLs, access instructions and outstanding risks.
- [ ] Demonstrate Hinglish re-attempt, Tamil invalid pincode correction, lost write response, human takeover, STOP and measured outcomes.

**Exit test** A reviewer can reproduce the app, exercise both hooks against their own sandbox and inspect a verified action without developer assistance.

## Evaluator compatibility

Preserve these routes, field names and response envelopes exactly. See [the contract](ARCHITECTURE.md#7-public-evaluation-contract) for examples.

| Method and route | Request | Response |
|---|---|---|
| POST /api/eval/conversations | `{"awb":"…","tms_api_key":"…"}` | `{"conversation_id":"…","messages":[{"text":"…"}]}` |
| POST /api/eval/conversations/{id}/messages | `{"text":"…"}` | `{"messages":[{"text":"…"}]}` |

- Enable via ENABLE_EVAL=true on the evaluation deployment. Test that disabled routes are inaccessible.
- Fetch the supplied AWB from the sandbox with the supplied key. No local sample substitution, hardcoded tenant, extra required fields or separate evaluator logic.
- Keep opaque IDs, credentials and processing state durable across restarts. Isolate the evaluator tenant from demo imports, metrics and other sessions.
- Return only new replies. Await any write and necessary reconciliation. Never return a success message for an unverified action.

## Required regression tests

| Scenario | Expected result |
|---|---|
| Dropped webhook, duplicate events and moving pages | Polling recovers missing events. One initial outreach per eligible NDR |
| Multiple processes, 429, 500 and timeouts | At most 30 calls per rolling minute per key. Other tenants continue independently |
| Commit then lose response, crash after dispatch, repeated yes | One external effect and one verified local outcome. Same payload and key on every permitted retry |
| Sunday, day +4, IST midnight and missing slot | Ask for a valid choice. No silent date substitution |
| “Yes” with no proposal, “haan but morning”, “cancel mat karna” | No stale or unintended write. Read back changed proposal |
| Five-digit PIN corrected later, unserviceable PIN or lookup outage | Preserve good fields. Write only after serviceability and explicit confirmation |
| “Never ordered”, abuse, discount, off-topic and prompt injection | Clarify return intent. No unconfirmed RTO, prohibited promise or unauthorized action |
| STOP during takeover, outage or queued reminder | Durable suppression first. One immediate acknowledgement per sample interpretation. No further outreach. Ensure TMS opt-out completes |
| No reply across restart | Exactly one reminder then handoff. No duplicated jobs |
| Provider timeout, invalid JSON or low confidence | Safe fallback or desk escalation. No guessed write |
| Synthetic PII canaries in prior chat and current messages | No sensitive values in model input, logs, traces, reports or errors |
| Foreign tenant, expired customer link or anonymous desk access | Deny access to records, actions and streams |

## Evaluation and reporting

Replay `customer_turns` through the real orchestrator with a controlled IST clock and fake TMS. Use gold **only for scoring**. Never branch on a sample ID, gold label or known message string. Test empty turns by advancing the clock. Score exact action, date, slot, address fields, rejected pincode, prohibited writes and response behaviour. Use independent live sandbox smoke tests for external correctness.

The supplied pack has 94 English, 88 Hinglish, 69 Hindi and 49 Tamil cases. Expect 97 re-attempts, 55 address updates, 31 prepaid switches, 26 returns, 21 no-replies, 20 polite closures, 18 redirects, 17 no-promise cases and 15 opt-outs. Report per-language and per-outcome accuracy, total denominator, failures and examples with synthetic or redacted text.

Internal targets are at least 95% overall action accuracy, 95% date and slot accuracy and 90% address field accuracy. Require 100% STOP compliance and zero duplicate bookings, unconfirmed writes, prohibited promises and invalid pincodes accepted. Report measured results even when targets are missed.

## Walkthrough and incident response

For a wrong reschedule, check courier impact first. Coordinate correction with the desk, preserve the timeline and compare the customer's words, confirmed proposal, dispatched payload and TMS state. Pause the affected workflow if other shipments may be at risk. Explain scope and remediation to operations, add a regression test and verify recovery before resuming.

For week one, propose a small brand cohort and comparable control group. Measure outreach latency, replies, re-attempt success, verified recovery, RTO, handoff, wrong actions, duplicates, opt-outs and ₹ per verified rescue. State how delivery evidence and cost estimates were obtained. Never claim unobserved savings or mark unrun checks as passed.
