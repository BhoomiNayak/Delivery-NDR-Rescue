# Discovery — Dellivery NDR Rescue

**Author:** Forward-deployed engineer  
**Date:** December 2026  
**Status:** Pilot build in progress

---

## Users

| User | Need |
|---|---|
| Customer | Resolve a failed delivery in their own language without calling a helpline |
| Desk agent | See the full shipment history, reply, and take control without duplicating courier work |
| Operations head | Measure RTO reduction, resolution time, and cost per rescue by brand |
| TMS engineer | Each confirmed change reaches the courier system once and only once |

## Current workflow (baseline)

A 40-person desk in Gurugram works from spreadsheets. They call customers by phone. Contact rate is roughly 35%. Couriers often mark shipments for return before the desk reaches the customer. Each RTO costs the brand ₹150–₹200 in freight.

## NDR volume and reasons

The sandbox seeds 2,000 NDR events. The pack reports: 757 unreachable, 462 address issue, 270 future delivery requested, 266 refused, 245 COD not ready. Language is absent for 613 of 2,000 events.

## Four-week goals

| Metric | Target |
|---|---|
| RTO rate | Down from 31% to below 24% on pilot brands |
| Re-attempt success | Above 70% |
| Median resolution time | Under 2 hours |
| Outreach SLA | Contact within 30 minutes of failed attempt |

Confirm cohort definition and control group with operations before claiming impact.

## Pilot scope

**In:** WhatsApp-style web chat, English + Hinglish + Hindi + Tamil, five NDR reasons, TMS write-back, desk takeover, reminders, measurement.

**Out of scope:** Real WhatsApp delivery, outbound voice calls, payment collection, refund decisions, courier route optimization.

## Definitions

- **NDR:** Non-delivery report. TMS record of a failed delivery attempt.
- **Contacted:** Distinct eligible NDR with initial outreach message dispatched.
- **Engaged:** Customer replied at least once.
- **Resolved:** Verified corrective TMS action (reattempt, address, prepaid) or confirmed return.
- **Rescued:** Eligible shipment successfully delivered after intervention (requires downstream evidence).
- **STOP:** Customer opt-out. Durable suppression. No further messages from any sender.

## Risks

| Risk | Mitigation |
|---|---|
| TMS is flaky (documented) | Bounded retries, idempotency keys, reconciliation on unknown outcome |
| Double-booking penalty for couriers | One action per confirmed proposal, deduplication at DB level |
| PII in model input | Local redaction before every model call; placeholder-only input |
| Late bot reply after human takeover | Atomic owner change; bot job cancelled on takeover |
| Rescue attribution | Downstream delivery evidence required; estimated costs labelled |

## Unresolved assumptions

1. STOP interpretation: single ack on first STOP, no further messages — pending ops confirmation.
2. Cohort definition for RTO measurement — not yet agreed with finance.
3. Brand policy overrides — pilot uses defaults; per-brand restrictions not yet configured.
4. Real WhatsApp delivery channel — deferred until core tests pass.
