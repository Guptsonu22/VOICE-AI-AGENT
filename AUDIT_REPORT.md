# Technical Audit Report — Shramii Voice AI Agent

**Audit Date:** 2026-12-27  
**Scope:** Full-stack inspection (`96` inspectable project files across backend, frontend, databases, data, docs, Docker config, and automated test suites)  
**Final Verified State:** Backend `pytest` **35 / 35 passed**; Frontend `vitest` **6 / 6 passed**; Playwright E2E **1 / 1 passed**; `ruff check` **0 errors**; TypeScript (`tsc --noEmit`) & Vite build **passed**; `alembic check` **0 drift**; `docker compose config --quiet` **passed**.

---

## 1. Project Inspection Summary

| Component | Inspected Files | Architecture & Verified Status |
|---|---|---|
| **Backend API (`backend/app/api/`)** | `routes.py`, `security.py`, `__init__.py`, `main.py`, `schemas/api.py` | 18 REST routes on FastAPI. Hardened with optional `API_AUTH_KEY`, sliding-window rate limiter (`RATE_LIMIT_PER_MINUTE`), `1 MB` payload guard (`413`), strict CORS method/header lists, security headers, `Idempotency-Key` support on `/api/calls/simulate`, sanitized `500` handler, and strict Pydantic validation. |
| **Agents & LangGraph (`backend/app/agents/`, `graph/`)** | `calling_agent.py`, `detail_agent.py`, `faq_rag_agent.py`, `decision_agent.py`, `handoff_agent.py`, `workflow.py`, `state.py` | 6-node LangGraph `StateGraph` (`calling_agent`, `detail_agent`, `faq_rag_agent`, `decision_agent`, `human_handoff`, `save_results`) with `MemorySaver` checkpointing and `AgentState`. Fixed state-gate leak so `no_answer`/`cancelled` visits cannot jump straight into `detail_agent` without re-confirming/rescheduling (`BUG-01`). |
| **LLM & RAG (`backend/app/services/`, `rag/`)** | `llm_service.py`, `orchestrator.py`, `knowledge_base.py` | Uses LangChain `ChatOpenAI.with_structured_output(ExtractedRepairDetails)`, `RecursiveCharacterTextSplitter`, `OpenAIEmbeddings` + `LocalTfidfEmbeddings` fallback. Added prompt-injection & secret-exfiltration guards, untrusted-input XML delimiters, `15s` LLM timeouts, and empty-vocabulary TF-IDF protection. |
| **Databases (`backend/app/database/`, `models/`, `alembic/`)** | `postgres.py`, `mongodb.py`, `seed.py`, `db_models.py`, `001_initial_schema.py` | 7 PostgreSQL tables with partial unique slot indexes (`uq_technician_slot_active`, `uq_appointment_active_slot`) + row-level `FOR UPDATE` locks verified under multi-threaded contention. 4 MongoDB Motor collections. Fixed `handoff_id` same-second collision (`BUG-02`). |
| **Frontend (`frontend/src/`, `frontend/tests/`)** | `App.tsx`, `Sidebar.tsx`, 7 pages, `useDashboardData.ts`, `useVoiceSpeech.ts`, `api.ts`, `types/index.ts`, `components.test.tsx` | Responsive React + TypeScript + Tailwind + Recharts dashboard connected to live API endpoints. Added `transcriptLoading` state + unmount cancellation guards (`UX-01`) and 6 Vitest component tests. |
| **E2E & DevOps** | `e2e/tests/dashboard.spec.ts`, `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`, `.gitignore` | Added Playwright E2E browser suite covering all 7 tabs and key edge cases. Hardened Dockerfiles with non-root users (`appuser`/`node`) and backend healthcheck. `.env` is ignored by `.gitignore` and zero secrets exist in built JS bundles. |

---

## 2. Prioritized Issue Register (`11` Findings Total)

| ID | Severity | Category | Summary | File(s) | Final Status |
|---|---|---|---|---|---|
| **SEC-01** | **High (P1)** | API Security | Missing optional `API_AUTH_KEY` guard, wildcard CORS methods/headers with credentials, missing security headers, no rate limiting, no `1 MB` payload cap, no idempotency cache | `main.py`, `routes.py`, `security.py`, `settings.py` | **FIXED & VERIFIED** |
| **SEC-02** | **High (P1)** | AI / RAG Security | Missing prompt-injection / secret-exfiltration detector, missing `<untrusted_*>` delimiters, and missing post-generation secret leak filter | `llm_service.py`, `knowledge_base.py`, `detail_agent.py` | **FIXED & VERIFIED** |
| **SEC-03** | **High (P1)** | External Credentials | Local `.env` `OPENAI_API_KEY` returned `HTTP 429 credit_balance_exhausted` (keys untracked & unexposed; LangSmith `LANGCHAIN_API_KEY` resolved & verified `200 OK` on AWS endpoint `https://aws.api.smith.langchain.com`) | `.env` (untracked) | **PARTIALLY RESOLVED (LangSmith Live; OpenAI Quota Open)** |
| **BUG-01** | **High (P1)** | LangGraph / Agent | `calling_agent_node` allowed `detail_turn` into `detail_agent` for `no_answer` and `cancelled` appointments | `calling_agent.py` | **FIXED & VERIFIED** |
| **BUG-02** | **High (P1)** | DB Concurrency | `create_human_handoff` second-granularity `handoff_id` could raise `UniqueViolation` on same-second escalations | `postgres.py` | **FIXED & VERIFIED** |
| **BUG-03** | **High (P1)** | Business Logic | `POST /api/schedule/assign` permitted technician slot booking onto `cancelled` or unresolved `urgent` (`human_handoff`) visits | `routes.py` | **FIXED & VERIFIED** |
| **API-01** | **Medium (P2)** | Validation & Resilience | Missing `max_length` bounds, blank-whitespace rejection, ID regex validation, LLM timeout/retry bounds, and empty-vocabulary TF-IDF catch | `schemas/api.py`, `llm_service.py`, `knowledge_base.py` | **FIXED & VERIFIED** |
| **INFRA-01** | **Medium (P2)** | Docker & DevOps | Dockerfiles ran as `root`; `docker-compose.yml` lacked backend healthcheck and `OPENAI_BASE_URL` / `API_AUTH_KEY` / `RATE_LIMIT_PER_MINUTE` env wiring | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example` | **FIXED (YAML validated; runtime Docker daemon offline)** |
| **QA-01** | **Medium (P2)** | Test Coverage | Missing security/injection suite, multi-threaded concurrency tests, `frontend/tests/` unit suite, and `e2e/` browser tests | `backend/tests/`, `frontend/tests/`, `e2e/` | **FIXED & VERIFIED** |
| **UX-01** | **Low (P3)** | Frontend UX & Errors | Missing `transcriptLoading` indicator & race guard on customer switch; missing sanitized global `500` handler | `CallingSimulatorPage.tsx`, `DetailCollectionPage.tsx`, `main.py` | **FIXED & VERIFIED** |
| **ENV-01** | **Low (P3)** | Local Tooling Env | Docker Desktop daemon offline locally (verified against live PostgreSQL 18 on `:5433` & MongoDB `:27017`); `mypy`/`bandit`/`pip-audit` not installed in `.venv` | Host Environment | **DOCUMENTED** |

---

## 3. Summary Counts
- **Files Inspected:** `96` (non-vendored project files)
- **Total Issues Found:** `11` (`0` Critical, `6` High, `3` Medium, `2` Low)
- **Fixed & Verified in Codebase:** `9` (`SEC-01`, `SEC-02`, `BUG-01`, `BUG-02`, `BUG-03`, `API-01`, `INFRA-01`, `QA-01`, `UX-01`)
- **Open External / Environment Items:** `2` (`SEC-03` `.env` external OpenAI credits & LangSmith key; `ENV-01` offline Docker Desktop engine & optional Python type/vuln CLI tools)
