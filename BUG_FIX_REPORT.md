# Bug Fix Report — Shramii Voice AI Agent

**Audit & Remediation Cycle:** 2026-12-27  
**Summary:** `9` codebase issues (`5` High/P1, `3` Medium/P2, `1` Low/P3) remediated and re-verified without regressions.

---

## Detailed Remediation Log

### 1. [BUG-01 | P1] `calling_agent_node` Permitted `no_answer` and `cancelled` Visits Into `detail_agent`
- **Issue**: Direct calls to `POST /api/details/collect` bypassed keypress confirmation checks when the customer's existing appointment status was `no_answer` (`A008`) or `cancelled` (`A009`).
- **Affected File**: [`backend/app/agents/calling_agent.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/agents/calling_agent.py)
- **Fix Implemented**: Added an explicit state gate inside `detail_turn` blocking progression to `detail_agent` when `appointment_record["status"] in {"no_answer", "cancelled"}` (unless explicitly initiating a reschedule request or calling `simulate` with `1`/`3`), routing cleanly back to `save_results` while preserving original status.
- **Verification**: [`test_state_gate_blocks_detail_agent_on_no_answer_and_cancelled`](file:///d:/VOICE%20AI%20AGENT/backend/tests/test_security_and_reliability.py) — **PASS**.

### 2. [BUG-02 | P1] Same-Second Primary Key Collision in `human_handoffs`
- **Issue**: `PostgresRepository.create_human_handoff` constructed `handoff_id` with second-level granularity (`HH-YYYYMMDDHHMMSS-<customer_id>`), risking `psycopg.errors.UniqueViolation` if two escalations fired for the same customer within 1 second.
- **Affected File**: [`backend/app/database/postgres.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/database/postgres.py)
- **Fix Implemented**: Added `-{uuid.uuid4().hex[:6].upper()}` entropy suffix to generated `handoff_id` strings.
- **Verification**: `test_rapid_handoff_ids_do_not_collide` created 5 rapid handoffs sequentially for `C001` within <1s with `5 / 5` unique IDs — **PASS**.

### 3. [BUG-03 | P1] Manual Slot Assignment Allowed on `cancelled` or Unresolved `urgent` Appointments
- **Issue**: `POST /api/schedule/assign` blocked `dnd_opt_out`, but allowed assigning a technician onto `cancelled` (`A009`) or unresolved `urgent` / `human_handoff` (`A010`) visits.
- **Affected File**: [`backend/app/api/routes.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/api/routes.py#L265-L276)
- **Fix Implemented**: Added explicit `HTTP 409 Conflict` guards blocking direct assignment for `cancelled` (requiring rescheduling first) and unresolved `urgent` / `human_handoff` cases.
- **Verification**: `test_schedule_assign_rejects_cancelled_and_urgent_handoff_with_409` verified `409 Conflict` on both `A009` and `A010` — **PASS**.

### 4. [SEC-01 | P1] API Auth, CORS, Rate Limiting, Payload Limit, Security Headers & Idempotency
- **Affected Files**: [`backend/app/api/security.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/api/security.py), [`backend/app/main.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/main.py), [`backend/app/api/routes.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/api/routes.py), [`backend/app/config/settings.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/config/settings.py)
- **Fix Implemented**: Implemented optional `API_AUTH_KEY` authentication, `InMemoryRateLimiter` (`RATE_LIMIT_PER_MINUTE`), `1 MB` payload cap (`413`), `Idempotency-Key` deduplication cache on `/api/calls/simulate`, explicit CORS method/header allowlists, HTTP security headers, and sanitized `500` exception handler.
- **Verification**: 5 dedicated tests in `test_security_and_reliability.py` — **PASS**.

### 5. [SEC-02 | P1] Prompt Injection & Secret Leakage Protection in AI & RAG Pipelines
- **Affected Files**: [`backend/app/services/llm_service.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/services/llm_service.py), [`backend/app/rag/knowledge_base.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/rag/knowledge_base.py), [`backend/app/agents/detail_agent.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/agents/detail_agent.py)
- **Fix Implemented**: Added `is_prompt_injection()`, `<untrusted_customer_message>` / `<retrieved_kb_context>` / `<untrusted_question>` XML prompt boundaries, `_SECRET_LEAK_RE` output scrubber, and immediate safe handoff routing on injection triggers.
- **Verification**: `test_prompt_injection_and_empty_embedding_defense` — **PASS**.

### 6. [API-01 | P2] Validation Bounds, LLM Timeouts & TF-IDF Resilience
- **Affected Files**: [`backend/app/schemas/api.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/schemas/api.py), [`backend/app/services/llm_service.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/services/llm_service.py), [`backend/app/rag/knowledge_base.py`](file:///d:/VOICE%20AI%20AGENT/backend/app/rag/knowledge_base.py)
- **Fix Implemented**: Added `ID_REGEX`, `max_length` constraints, non-blank `@field_validator` checks, `timeout=self.settings.llm_timeout_seconds` (`15s`) + `max_retries=1` on `ChatOpenAI`, and `ValueError` catch in `LocalTfidfEmbeddings`.
- **Verification**: Verified via `test_payload_size_limit_and_input_validation` & `test_prompt_injection_and_empty_embedding_defense` — **PASS**.

### 7. [INFRA-01 | P2] Non-Root Docker Containers & Compose Healthchecks
- **Affected Files**: [`backend/Dockerfile`](file:///d:/VOICE%20AI%20AGENT/backend/Dockerfile), [`frontend/Dockerfile`](file:///d:/VOICE%20AI%20AGENT/frontend/Dockerfile), [`docker-compose.yml`](file:///d:/VOICE%20AI%20AGENT/docker-compose.yml), [`.env.example`](file:///d:/VOICE%20AI%20AGENT/.env.example)
- **Fix Implemented**: Configured non-root users (`appuser`, `node`), backend HTTP `/health` check, and environment variable pass-throughs (`OPENAI_BASE_URL`, `API_AUTH_KEY`, `RATE_LIMIT_PER_MINUTE`).
- **Verification**: `docker compose config --quiet` passed (`exit 0`); container startup unverified locally (Docker daemon offline).

### 8. [QA-01 | P2] Comprehensive Backend, Frontend & Browser E2E Suites
- **Affected Files**: [`backend/tests/test_security_and_reliability.py`](file:///d:/VOICE%20AI%20AGENT/backend/tests/test_security_and_reliability.py), [`frontend/tests/components.test.tsx`](file:///d:/VOICE%20AI%20AGENT/frontend/tests/components.test.tsx), [`e2e/tests/dashboard.spec.ts`](file:///d:/VOICE%20AI%20AGENT/e2e/tests/dashboard.spec.ts)
- **Verification**: `34` backend tests + `6` frontend unit tests + `1` Playwright E2E flow passed after final edits.

### 9. [UX-01 | P3] Transcript Loading States & Unmount Race Guards
- **Affected Files**: [`frontend/src/pages/CallingSimulatorPage.tsx`](file:///d:/VOICE%20AI%20AGENT/frontend/src/pages/CallingSimulatorPage.tsx), [`frontend/src/pages/DetailCollectionPage.tsx`](file:///d:/VOICE%20AI%20AGENT/frontend/src/pages/DetailCollectionPage.tsx)
- **Fix Implemented**: Added `transcriptLoading` indicator UI (`data-testid="transcript-loading"` / `"detail-transcript-loading"`) and async `cancelled` cleanup guards on customer switches.
- **Verification**: Verified by Vitest test `"shows transcript loading indicator while fetching appointment history"` and live Playwright E2E suite — **PASS**.
