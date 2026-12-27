# Functional Test Report — Shramii Voice AI Agent

**Execution Date:** 2026-12-27 (Executed after final code edits)  
**Test Summary:** **42 / 42 Automated Tests Passed** (`35` Backend Pytest + `6` Frontend Vitest + `1` Playwright E2E Browser Flow)

---

## 1. Execution Totals by Suite

| Suite | Command | Passed | Failed | Skipped | Duration |
|---|---|---|---|---|---|
| **Backend Pytest (`backend/tests/`)** | `python -m pytest -v --tb=short` | **35** | **0** | **0** | `61.51s` |
| **Frontend Vitest (`frontend/tests/`)** | `npm test` (`vitest run`) | **6** | **0** | **0** | `8.44s` |
| **Playwright E2E (`e2e/tests/`)** | `npx playwright test --reporter=list` | **1** | **0** | **0** | `11.9s` |
| **Live Browser Validation** | Interactive subagent inspection (`http://127.0.0.1:5173/`) | **PASS** | — | — | Zero console/HTTP errors |
| **Total** | | **42** | **0** | **0** | |

---

## 2. Mandatory Assignment Cases (Cases 1–8) Verified in `test_mandatory_cases.py`

| Case | Scenario | Trigger / Input | Observed Actual Result | Status |
|---|---|---|---|---|
| **Case 1** | Wrong Key (`7`) | `C001`: `"7"` then retry `"1"` | Saved `wrong_key`, prompted valid keys (`1`, `2`, `3`), allowed retry `"1"` -> `confirmed` | **PASS** |
| **Case 2** | No Answer | `C002`: `simulate_no_answer=true` | Saved `no_answer`, halted before `detail_agent`, zero technician slots locked | **PASS** |
| **Case 3** | Confirm Reversal | `C003`: `"1"`, then `"Actually, I will not be home."` | Revoked `confirmed` status cleanly, transitioned to `rescheduled` / clarification | **PASS** |
| **Case 4** | Ambiguous Time | `C004`: `"Come sometime after lunch, maybe..."` | Marked `preferred_time_slot` missing, flagged `needs_clarification=true`, created human handoff, locked zero slots | **PASS** |
| **Case 5** | Full Slot Conflict | `C001`: `"14:00-16:00"` check / `"10:00-12:00"` all 3 techs full | Refused double booking across `T001`–`T003`, offered open alternative slots and waiting-list placement | **PASS** |
| **Case 6** | Burning Smell Hazard | `C003`: burning smell / smoke input | Marked `urgency="urgent"`, instructed power switch-off & unplugging without remote diagnosis, immediate `human_handoff` created | **PASS** |
| **Case 7** | Unknown Repair Pricing | RAG query `"How much will the repair cost?"` | Returned exact string `"I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."` and created `unknown_faq_pricing` handoff | **PASS** |
| **Case 8** | Do-Not-Call (`DND`) | `C002`: `"Do not call me again."`, followed by subsequent `calls/start` | Persisted `dnd_opt_out=True` & `do_not_call`; subsequent outbound call attempt blocked | **PASS** |

---

## 3. Additional Functional, Graph, DB, Security & UI Coverage

- **LangGraph Nodes (`test_graph_nodes.py` — 5 tests)**: Verified all 6 node functions (`calling_agent`, `detail_agent`, `faq_rag_agent`, `decision_agent`, `human_handoff`, `save_results`) and every conditional routing branch.
- **API, ORM, RAG & Waitlist Promotion (`test_api_and_db.py` — 10 tests)**: Verified `10 / 3 / 4` seed state, cancellation (`A005`) promoting waitlist `W001 (C011)` to `T001 10:00-12:00`, Hindi (Devanagari) & Hinglish extraction, `10`-line `training_examples.jsonl` schema validation, `uq_technician_slot_active` / `uq_appointment_active_slot` DB `UniqueViolation`, and SQL/Mongo monitoring demo queries.
- **Security, State Gates & Concurrency (`test_security_and_reliability.py` — 12 tests)**: Verified `API_AUTH_KEY` `401`/`200`, CORS allowlist, security headers, `413` >1 MB guard, `429` rate limiter, `Idempotency-Key` replay deduplication, `409` on cancelled/urgent assign (`BUG-03`), `no_answer`/`cancelled` detail state gate (`BUG-01`), rapid handoff ID uniqueness (`BUG-02`), prompt-injection defense, `LANGSMITH_*` / `LANGCHAIN_*` env alias compatibility, and synchronized `ThreadPoolExecutor` double-booking prevention.
- **Frontend Unit & E2E (`frontend/tests/components.test.tsx` + `e2e/tests/dashboard.spec.ts`)**: Verified `StatusBadge`, `LoadingSkeleton`, `OverviewPage`, `HumanHandoffPage`, `CallingSimulatorPage` transcript loading indicator, and end-to-end navigation + workflow mutations across all 7 live dashboard views.
