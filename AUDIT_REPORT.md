# Technical Audit Report — Shramii Voice AI Agent

**Audit Date:** 2026-12-27  
**Scope:** Complete codebase inspection (83 project files across backend, frontend, databases, data, docs, Docker, and tests)  
**Baseline State Observed:** 23 existing backend Pytest tests passing; TypeScript/Vite build passing; PostgreSQL 18 (`127.0.0.1:5433`) and MongoDB (`127.0.0.1:27017`) live; Docker Desktop engine offline locally.

---

## 1. Project Inspection Summary

| Component | Inspected Files | Architecture & Observations |
|---|---|---|
| **Backend API (`backend/app/api/`)** | `routes.py`, `__init__.py`, `main.py` | 18 REST endpoints implemented with FastAPI & Pydantic DTOs; lacks optional auth guard, rate limiting, strict CORS method/header allowlists, and body size limit. |
| **Agents & LangGraph (`backend/app/agents/`, `graph/`)** | `calling_agent.py`, `detail_agent.py`, `faq_rag_agent.py`, `decision_agent.py`, `handoff_agent.py`, `workflow.py` | 6-node `StateGraph` with `AgentState` and `MemorySaver`. Bug found: `detail_turn` does not block `cancelled` or `no_answer` visits from entering `detail_agent`. |
| **LLM & RAG (`backend/app/services/`, `rag/`)** | `llm_service.py`, `orchestrator.py`, `knowledge_base.py` | Uses LangChain `ChatOpenAI.with_structured_output`, `RecursiveCharacterTextSplitter`, `OpenAIEmbeddings` / TF-IDF fallback. Lacks LLM timeouts, prompt-injection delimiters/guards, and empty-KB TF-IDF guard. |
| **Databases (`backend/app/database/`, `models/`, `alembic/`)** | `postgres.py`, `mongodb.py`, `seed.py`, `db_models.py`, `001_initial_schema.py` | 7 SQLAlchemy ORM models match PostgreSQL schema with partial unique slot indexes; 4 Motor MongoDB collections. Bug found: `handoff_id` timestamp format can collide within the same second. |
| **Frontend (`frontend/src/`)** | `App.tsx`, `Sidebar.tsx`, 7 pages, 2 hooks, `api.ts`, `types/index.ts` | Clean React + TypeScript + Tailwind + Recharts UI connected to real endpoints. Missing `frontend/tests/`, `e2e/`, and transcript loading indicators when switching customers. |
| **DevOps & Secrets** | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`, `.gitignore` | `.env` is properly ignored by `.gitignore` and untracked in Git; built JS bundle contains zero secrets. Containers lack non-root users & healthchecks; local `.env` contains an invalid/unauthorized `LANGCHAIN_API_KEY` (`403 Forbidden`). |

---

## 2. Prioritized Issue Register

| ID | Severity | Area | Summary | File(s) | Status |
|---|---|---|---|---|---|
| **SEC-01** | **High (P1)** | API Security | Missing optional `API_AUTH_KEY` enforcement, wildcard CORS methods/headers with credentials, missing security headers, and no rate limiting or body size guard | `main.py`, `routes.py`, `settings.py` | Fixing |
| **SEC-02** | **High (P1)** | AI / RAG Security | Missing prompt-injection / secret-exfiltration detector and untrusted-context XML delimiters in LLM & RAG prompts | `llm_service.py`, `knowledge_base.py`, `detail_agent.py` | Fixing |
| **SEC-03** | **High (P1)** | Secrets / LangSmith | Local `.env` `LANGCHAIN_API_KEY` rejected with `403 Forbidden` by LangSmith ingest endpoint (secret not exposed or committed to git) | `.env` (untracked) | Rotation recommended |
| **BUG-01** | **High (P1)** | LangGraph / Agent | `calling_agent_node` forwards `detail_turn` to `detail_agent` even when appointment is `no_answer` or `cancelled` | `calling_agent.py` | Fixing |
| **BUG-02** | **High (P1)** | PostgreSQL Concurrency | `create_human_handoff` generates second-granularity `handoff_id` without random suffix -> PK `UniqueViolation` on same-second escalations | `postgres.py` | Fixing |
| **BUG-03** | **High (P1)** | Business Logic | `POST /api/schedule/assign` allows manual slot assignment onto `cancelled` or `urgent` (`human_handoff`) appointments | `routes.py` | Fixing |
| **API-01** | **Medium (P2)** | Validation & Reliability | Missing whitespace/regex validation on Pydantic strings/IDs, missing `ChatOpenAI` timeout/retry bounds, and `TfidfVectorizer` crash on empty KB | `schemas/api.py`, `llm_service.py`, `knowledge_base.py` | Fixing |
| **INFRA-01** | **Medium (P2)** | Docker & DevOps | Dockerfiles run as root; `docker-compose.yml` lacks `backend`/`frontend` healthchecks and `OPENAI_BASE_URL` / `API_AUTH_KEY` pass-through | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Fixing |
| **QA-01** | **Medium (P2)** | Test Coverage | Missing `frontend/tests/`, `e2e/` Playwright suite, security/injection tests, and simultaneous double-booking thread stress tests | `backend/tests/`, `frontend/tests/`, `e2e/` | Fixing |
| **UX-01** | **Low (P3)** | Frontend UX | Missing transcript fetch loading indicator when switching customers in Calling & Detail views; missing structured `500` exception handler masking raw tracebacks | `CallingSimulatorPage.tsx`, `DetailCollectionPage.tsx`, `main.py` | Fixing |
