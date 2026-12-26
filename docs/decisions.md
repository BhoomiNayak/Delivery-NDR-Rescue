# Architecture decisions

## Gemini 3.5 Flash Lite as the LLM

Chosen for the free tier (15 RPM, 1M TPD). The model only classifies intent — it never receives raw PII, never executes actions. All decisions (date validation, eligibility, confirmation) stay in Python code. If the model returns invalid JSON or times out, the orchestrator falls back to human handoff.

## Decisions stay in code, model only classifies

The model returns a structured intent enum + a small set of extracted placeholders. It has no tools, no credentials and no access to shipment data. This keeps latency low, makes behaviour auditable, and means every safety rule (STOP, no-promise, Sunday exclusion) is deterministic regardless of model behaviour.

## PostgreSQL for rate-limit serialization

The rolling-window rate reservation table serializes requests across multiple API processes and the worker. Using DB time (not wall clock) prevents drift. The alternative (Redis) adds a dependency without meaningful benefit at pilot scale.

## One idempotency key per confirmed proposal

The key is generated at proposal creation and never changed. Any number of retries, crashes or duplicate confirmations use the same payload and key. The TMS deduplicates on its side. If a response is lost, reconciliation reads fresh shipment state and matches the intended action.

## STOP: single ack, no further messages

Architecture note §4 specifies this: one acknowledgement in the immediate response, no separate outbound job, repeated STOP returns empty. This matches the sample gold expectation. Pending ops confirmation of the interpretation.

## SHA-256 PBKDF2 for desk passwords

bcrypt on the installed version had a runtime bug with the Windows native backend. PBKDF2-HMAC-SHA256 (100k iterations) is used as a fallback and is secure enough for the pilot desk (not customer-facing). Switch to bcrypt or Argon2 on a Linux production deployment.

## FastAPI serves the React SPA

Single origin avoids CORS complexity for the customer chat link. The `/assets` mount + SPA fallback catch-all route works in production. In dev, Vite proxies `/api` to the FastAPI port.
