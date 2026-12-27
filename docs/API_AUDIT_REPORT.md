# API & Backend Audit Report

**Target:** `backend/app/api/routes.py`, `backend/app/main.py`, `backend/app/schemas/api.py`

## 1. Endpoint Inventory & Baseline Audit

| Method & Path | Schema / Validation | Status Codes | Baseline Findings | Remediation |
|---|---|---|---|---|
| `GET /health` | None | `200` | Lightweight root probe; safe | Retained |
| `GET /api/health` | None | `200` | Checks PG & Mongo; reports LLM mode & LangSmith flag without leaking secrets | Retained + sanitized error handling |
| `POST /api/reset-demo-data` | None | `200` | Resets PG & Mongo; previously unguarded if exposed publicly | Protected by optional `API_AUTH_KEY` + rate limit |
| `GET /api/dashboard/overview` | None | `200` | Real live SQL aggregates + Mongo decision logs | Verified live |
| `GET /api/customers`, `/customers/{customer_id}` | `customer_id` path | `200`, `404` | Lacked regex ID format validation & auth option | Added regex validation & optional auth |
| `GET /api/technicians`, `/appointments`, `/appointments/{id}` | `appointment_id` path | `200`, `404` | Real PG + Mongo reads | Added regex validation & optional auth |
| `POST /api/calls/start`, `/calls/simulate` | `CallStartRequest`, `CallSimulateRequest` | `200`, `404`, `422` | Lacked `max_length` bounds & rate limiting | Added length/pattern validation, `Idempotency-Key` support, & rate limit |
| `POST /api/details/collect` | `DetailCollectRequest` | `200`, `404`, `422` | Accepted whitespace-only `"   "` and oversized messages; allowed `no_answer`/`cancelled` visits to enter detail collection | Added non-blank & `max_length=2000` validator + state gate in `calling_agent` |
| `GET /api/schedule/technicians`, `/waiting-list` | None | `200` | Real grouped schedule & conflict check | Verified live |
| `POST /api/schedule/assign` | `ScheduleAssignRequest` | `200`, `400`, `404`, `409`, `422` | Checked DND (`409`), but allowed booking onto `cancelled` or `urgent` safety handoff visits | Added `409 Conflict` guard for `cancelled` and unresolved `urgent` cases |
| `GET /api/handoffs`, `PATCH /api/handoffs/{id}` | `HandoffUpdateRequest` | `200`, `404`, `422` | `resolution_notes` lacked `max_length` | Added `max_length=1000` |
| `GET /api/rag/documents`, `POST /api/rag/query` | `RAGQueryRequest` | `200`, `422` | Accepted blank `"   "` questions & lacked prompt-injection defense + rate limit | Added non-blank validator, `max_length=1000`, injection check, & rate limit |
| `GET /api/monitoring/logs` | None | `200` | Returns LangGraph logs, LangSmith status, and live PG/Mongo demo queries | Verified live |

## 2. Middleware & Transport Controls Added
- **CORS Hardening**: Replaced wildcard `allow_methods=["*"]` / `allow_headers=["*"]` with explicit method (`GET, POST, PATCH, OPTIONS`) and header allowlists (`Content-Type, Authorization, X-API-Key, Idempotency-Key`).
- **Security Headers Middleware**: Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Permissions-Policy: camera=(), geolocation=()`.
- **Payload Size Guard & Global Exception Handler**: Added `1 MB` request size guard (`413 Payload Too Large`) and structured `500` JSON handler that logs server-side without leaking stack traces to clients.
- **Rate Limiter & Optional API Key**: Added configurable `RATE_LIMIT_PER_MINUTE` and `API_AUTH_KEY` protection across `/api/*` endpoints.
