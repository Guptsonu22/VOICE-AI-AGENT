# API & Backend Audit Report

**Target:** `backend/app/api/routes.py`, `backend/app/api/security.py`, `backend/app/main.py`, `backend/app/schemas/api.py`  
**Post-Fix Verification:** `34 / 34` Pytest tests passed (`test_api_and_db.py`, `test_mandatory_cases.py`, `test_graph_nodes.py`, `test_security_and_reliability.py`)

---

## 1. Endpoint Inventory, Validation & Security Verification

| Method & Path | Schema / Validation | Verified Status Codes | Findings & Hardening Applied | Retest Result |
|---|---|---|---|---|
| `GET /health` | None | `200` | Lightweight liveness probe for Docker/orchestrator | **PASS** |
| `GET /api/health` | None | `200` | Live PG + MongoDB connectivity check + LLM/LangSmith status flags without exposing secrets | **PASS** |
| `POST /api/reset-demo-data` | `verify_api_auth` (when `API_AUTH_KEY` set) | `200`, `401`, `429` | Deterministic 10/3/4 PG+Mongo reset; guarded by optional API key + rate limit | **PASS** |
| `GET /api/dashboard/overview` | `verify_api_auth` | `200`, `401`, `429` | Live SQL + Mongo aggregates (median `6.86 ms` in-process) | **PASS** |
| `GET /api/customers`, `/customers/{customer_id}` | `ID_REGEX` (`^[A-Za-z0-9\-_]{1,32}$`) | `200`, `401`, `404`, `422` | Rejects SQLi/XSS characters cleanly with `422`; `404` on missing `C999` | **PASS** |
| `GET /api/technicians`, `/appointments`, `/appointments/{appointment_id}` | `ID_REGEX` | `200`, `401`, `404`, `422` | Live PG + Mongo merged appointment & transcript retrieval | **PASS** |
| `POST /api/calls/start`, `/calls/simulate` | `CallStartRequest`, `CallSimulateRequest` | `200`, `401`, `404`, `413`, `422`, `429` | Added `ID_REGEX`, `max_length=2000`, DND enforcement, & `Idempotency-Key` duplicate-replay protection | **PASS** |
| `POST /api/details/collect` | `DetailCollectRequest` | `200`, `401`, `404`, `413`, `422`, `429` | Added blank-whitespace validator (`422`), prompt-injection guard (`SEC-02`), and `no_answer`/`cancelled` state gate (`BUG-01`) | **PASS** |
| `GET /api/schedule/technicians`, `/waiting-list` | `verify_api_auth` | `200`, `401` | Grouped 3-tech tomorrow schedule, open slots, & zero-conflict audit (`conflicts_detected == 0`) | **PASS** |
| `POST /api/schedule/assign` | `ScheduleAssignRequest` | `200`, `400`, `401`, `404`, `409`, `422` | Enforces `400` if `customer_id`/`waiting_id` missing, `409` on DND, `cancelled`, & unresolved `urgent`/`human_handoff` (`BUG-03`), prevents full-slot double booking | **PASS** |
| `GET /api/handoffs`, `PATCH /api/handoffs/{handoff_id}` | `HandoffUpdateRequest`, `ID_REGEX` | `200`, `401`, `404`, `422` | Added `max_length=1000` on `resolution_notes`; validates allowed status literals | **PASS** |
| `GET /api/rag/documents`, `POST /api/rag/query` | `RAGQueryRequest` | `200`, `401`, `413`, `422`, `429` | Rejects blank whitespace (`422`), `>1 MB` JSON (`413`), prompt injection -> human escalation, preserves exact non-hallucination price refusal | **PASS** |
| `GET /api/monitoring/logs` | `verify_api_auth` | `200`, `401` | Exposes MongoDB decision logs, transcripts, handoffs, & live PG/Mongo demo queries | **PASS** |

---

## 2. Middleware & Cross-Cutting Controls Verified
- **CORS Allowlist**: Explicit `allow_methods=["GET", "POST", "PATCH", "OPTIONS"]` and `allow_headers=["Content-Type", "Authorization", "X-API-Key", "Idempotency-Key"]`; confirmed untrusted origins (`https://untrusted.example.com`) receive no `access-control-allow-origin` header.
- **Security Headers**: Verified `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), geolocation=()`, and `Cache-Control: no-store` on `/api/*`.
- **Rate Limiting & Payload Size**: Verified `429 Too Many Requests` with `Retry-After` header under sliding-window threshold and `413` on payloads exceeding `1 MB`.
- **Sanitized Error Handling**: Malformed JSON yields `422` without server crash; unhandled errors log server-side and return sanitized `500` JSON without tracebacks or DB URLs.
