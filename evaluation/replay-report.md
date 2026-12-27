# Pilot conversation replay

**Action match** 300/300 (100.0%) · **Action and required fields** 300/300 (100.0%)

All 300 pilot cases are included. Errors and handoffs count as misses when a different outcome was expected.
This is an isolated workflow test with production routing and a simulated TMS. It does not establish live delivery recovery or production endpoint reliability.

| Expected outcome | Action | With required fields |
|---|---:|---:|
| address_update | 55/55 (100.0%) | 55/55 (100.0%) |
| close_politely | 20/20 (100.0%) | 20/20 (100.0%) |
| no_promise | 17/17 (100.0%) | 17/17 (100.0%) |
| no_reply | 21/21 (100.0%) | 21/21 (100.0%) |
| opt_out | 15/15 (100.0%) | 15/15 (100.0%) |
| prepaid | 31/31 (100.0%) | 31/31 (100.0%) |
| reattempt | 97/97 (100.0%) | 97/97 (100.0%) |
| redirect | 18/18 (100.0%) | 18/18 (100.0%) |
| rto | 26/26 (100.0%) | 26/26 (100.0%) |

| Language | Action | With required fields |
|---|---:|---:|
| en | 94/94 (100.0%) | 94/94 (100.0%) |
| hi | 69/69 (100.0%) | 69/69 (100.0%) |
| hinglish | 88/88 (100.0%) | 88/88 (100.0%) |
| ta | 49/49 (100.0%) | 49/49 (100.0%) |

## Mismatches

| Observed result on failed cases | Count |
|---|---:|

## Interpretation and limits

- Local intent rules run before the configured gemini-3.5-flash-lite fallback. External model requests: 0. Provider failures: 0. This replay cannot establish provider reliability on novel inputs.
- The supplied examples informed the local rules. This is a regression score on known examples, not a held-out estimate. No sample IDs, gold labels or reference payloads are passed to the agent.
- Addresses are parsed locally. The strict score compares street, landmark and pincode for address updates, and date and slot for re-attempts. Reference date is Monday 21 December 2026 IST.
- Simulated serviceability accepts syntactically valid six-digit PINs. Observed five-digit PIN clarification turns: 11.
- The writer uses a simulated success response. Checks require a preceding confirmation state for writes and at most one write per case. Lost responses and remote effects are outside this test.
- STOP checks one acknowledgement, one queued opt-out and silence on repeated STOP. It does not verify remote suppression. Silent cases advance due jobs locally and require one reminder plus human handoff.
- Redirect, polite closure and no-promise outcomes use template matches. No independent translation or free-text safety grading was performed.
- Synthetic shipments, synthetic greeting fields, SQLite and local worker execution. No production shipments were changed.

## Reproduce

With backend and test dependencies installed, the pilot pack in raw/ and a configured model key in backend/.env, run from the repository root. Unrecognized inputs can use the configured Gemini quota. Use only the supplied synthetic dataset.

```sh
python evaluation/replay.py
python evaluation/summarize.py
```

See [sanitized case results](replay-report.json) for the outcome and field-match flag of each case.
