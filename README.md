# Shramii Voice AI Agent System

A full-stack, LangGraph-orchestrated **AI-Powered Home Appliance Repair Appointment Confirmation & Dispatch System** built with FastAPI, LangChain, LangGraph, LangSmith, PostgreSQL, MongoDB, React, TypeScript, Tailwind CSS, and Recharts.

---

## 1. Scenario & Capabilities

- **10 Scheduled Visits Tomorrow** (`C001`–`C010` / `A001`–`A010`) across Washing Machines, Air Conditioners, Refrigerators, Microwaves, Water Purifiers, and Dishwashers.
- **3 Active Technicians** (`T001 Rajesh Kumar`, `T002 Amit Verma`, `T003 Priya Nair`), each with specialty matching and a 5-visit daily capacity across five 2-hour arrival windows (`09:00-11:00` through `16:00-18:00`).
- **4 Waiting-List Customers** (`W001`–`W004` / `C011`–`C014`) automatically considered when a confirmed visit cancels.
- **Zero-Call Simulation + Optional Browser Voice**: Interactive text simulation with optional browser Web Speech API microphone (STT) and speaker (TTS) support—no external phone calls placed.

---

## 2. Architecture & LangGraph Orchestration

Three specialized agents execute inside a 6-node **LangGraph `StateGraph`** (`backend/app/graph/workflow.py`) sharing `AgentState`:

1. **`calling_agent`** (`backend/app/agents/calling_agent.py`): Emits the exact outbound prompt, validates keys `1` (confirm), `2` (cancel), `3` (reschedule), handles wrong keys (`7`), `no_answer`, and enforces `dnd_opt_out` compliance.
2. **`detail_agent`** (`backend/app/agents/detail_agent.py`): Collects appliance problem, address landmark, and preferred time slot in **English, Hindi (Devanagari), and Hinglish** into a Pydantic-validated JSON schema (`ExtractedRepairDetails`). Detects post-confirm unavailability (`"Actually, I will not be home"`), ambiguous times (`"Come sometime after lunch, maybe"`), and safety-critical hazards (`burning smell`, `smoke`, `sparks`) without remote diagnosis.
3. **`faq_rag_agent`** (`backend/app/agents/faq_rag_agent.py` + `backend/app/rag/knowledge_base.py`): Uses LangChain document splitting (`RecursiveCharacterTextSplitter`) and vector cosine retrieval over `data/faq.md` and `data/price_list.md`. Never fabricates repair prices—if exact pricing is unavailable, replies `"I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."` and routes to `human_handoff`.
4. **`decision_agent`** (`backend/app/agents/decision_agent.py`): Evaluates availability, prevents double booking, assigns technicians, offers alternative slots or waiting-list placement when full, and automatically promotes waiting-list customers upon cancellation.
5. **`human_handoff`** (`backend/app/agents/handoff_agent.py`): Creates prioritized support review records in PostgreSQL and MongoDB with one-line decision reasons.
6. **`save_results`**: Atomically commits PostgreSQL mutations and writes conversation transcripts, extracted JSON, and execution traces to MongoDB.

---

## 3. Why PostgreSQL vs. MongoDB?

| Database | Stored Entities | Architectural Rationale |
|---|---|---|
| **PostgreSQL** | `customers`, `technicians`, `appointments`, `waiting_list`, `call_responses`, `technician_schedules`, `human_handoffs` | Requires strict **ACID transactions**, foreign keys, and **storage-layer uniqueness** so two customers can never double-book the same technician slot. Partial unique index `uq_technician_slot_active` (`UNIQUE (technician_id, scheduled_date, time_slot) WHERE status = 'booked'`) guarantees concurrency safety while preserving historical `released` rows. |
| **MongoDB** | `call_transcripts`, `extracted_customer_details`, `agent_decision_logs`, `human_handoff_cases` | Stores variable-length multilingual dialogue turns, evolving LLM JSON extraction payloads (`missing_fields`, confidence scores), full LangGraph node execution logs, and embedded conversation snapshots for human reviewers without rigid join migrations. |

### SQL Query: Tomorrow's Schedule Grouped by Technician

```sql
SELECT
    t.technician_id,
    t.name AS technician_name,
    t.service_zone,
    COUNT(ts.id) FILTER (WHERE ts.status = 'booked') AS booked_slots,
    t.max_daily_capacity,
    COALESCE(
        JSON_AGG(
            JSON_BUILD_OBJECT(
                'time_slot', ts.time_slot,
                'appointment_id', a.appointment_id,
                'customer_id', c.customer_id,
                'customer_name', c.name,
                'appliance_type', a.appliance_type,
                'problem_description', a.problem_description,
                'address_landmark', c.address_landmark,
                'appointment_status', a.status,
                'assigned_reason', ts.assigned_reason
            ) ORDER BY ts.time_slot
        ) FILTER (WHERE ts.id IS NOT NULL AND ts.status = 'booked'),
        '[]'::json
    ) AS schedule
FROM technicians t
LEFT JOIN technician_schedules ts
    ON ts.technician_id = t.technician_id
    AND ts.scheduled_date = CURRENT_DATE + INTERVAL '1 day'
    AND ts.status = 'booked'
LEFT JOIN appointments a ON a.appointment_id = ts.appointment_id
LEFT JOIN customers c ON c.customer_id = ts.customer_id
GROUP BY t.technician_id, t.name, t.service_zone, t.max_daily_capacity
ORDER BY t.technician_id;
```

### MongoDB Document Example & Human Handoff Query

Full schema and examples live in [`database/mongodb_examples.js`](database/mongodb_examples.js).

```javascript
// Example document in extracted_customer_details
{
  "customer_id": "C001",
  "appointment_id": "A001",
  "appliance_type": "Washing Machine",
  "problem_description": "Machine is not draining water",
  "address_landmark": "Near City Mall",
  "preferred_time_slot": "14:00-16:00",
  "language": "English",
  "urgency": "normal",
  "requires_human": false,
  "missing_fields": [],
  "extraction_confidence": 0.95,
  "trace_id": "langgraph-run-demo-001"
}

// Query finding cases sent to human support
db.human_handoff_cases
  .find({ review_status: { $in: ["pending", "in_review", "resolved"] } })
  .sort({ urgency: -1, created_at: -1 });
```

---

## 4. Repository Structure

```text
shramii-voice-ai-agent/
├── backend/
│   ├── alembic/             # Alembic database migrations (001_initial_schema.py)
│   ├── alembic.ini
│   ├── app/
│   │   ├── agents/          # calling_agent, detail_agent, faq_rag_agent, decision_agent, handoff_agent
│   │   ├── api/             # FastAPI REST routes
│   │   ├── config/          # Pydantic Settings & LangSmith env config
│   │   ├── database/        # PostgreSQL SQLAlchemy/psycopg repo + MongoDB Motor repo + seeding
│   │   ├── graph/           # 6-node LangGraph StateGraph & conditional routing
│   │   ├── models/          # SQLAlchemy 2.0 ORM models (db_models.py) + AgentState TypedDict
│   │   ├── rag/             # LangChain splitter + OpenAI / TF-IDF cosine vector retriever
│   │   ├── schemas/         # Pydantic structured output & API DTOs
│   │   ├── services/        # LLM extraction + multilingual fallback & orchestrator
│   │   └── main.py
│   ├── tests/               # 35 tests: 8 mandatory cases, 5 graph tests, 10 API/DB, 12 security/concurrency
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/      # Sidebar, StatusBadge, LoadingSkeleton
│   │   ├── hooks/           # useDashboardData, useVoiceSpeech (Web Speech STT/TTS)
│   │   ├── pages/           # 7 dashboard views (Overview, Calling, Details, Schedule, Handoffs, RAG, Monitor)
│   │   ├── services/        # Typed REST client
│   │   ├── types/
│   │   ├── App.tsx
│   │   └── vite-env.d.ts
│   ├── tests/               # 6 Vitest + Testing Library component/UX unit tests
│   ├── package.json
│   └── Dockerfile
├── e2e/
│   ├── tests/dashboard.spec.ts # Playwright E2E browser workflow test
│   └── playwright.config.ts
├── data/
│   ├── faq.md               # Service policies, hours, safety & warranty FAQ
│   ├── price_list.md        # Diagnostic visit fee list (with explicit pricing boundaries)
│   ├── mock_customers.json  # Deterministic 10 appointments, 3 techs, 4 waiting list
│   └── training_examples.jsonl # 10 English/Hindi/Hinglish JSONL extraction samples
├── database/
│   ├── postgres_schema.sql
│   ├── seed_data.sql
│   └── mongodb_examples.js
├── docs/
│   ├── architecture.md
│   ├── integration_design.md
│   ├── agent_flow.md
│   ├── api_documentation.md
│   └── demo_script.md
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 5. Setup & Running Locally

### Option A: Docker Compose (Recommended Full Stack)

1. Copy `.env.example` to `.env` and optionally add `OPENAI_API_KEY` and `LANGCHAIN_API_KEY` (leave blank to run in deterministic offline mode):
   ```bash
   cp .env.example .env
   ```
2. Launch PostgreSQL, MongoDB, FastAPI backend, and React frontend:
   ```bash
   docker compose up --build -d
   ```
3. Access:
   - **Frontend Dashboard**: `http://localhost:5173`
   - **Backend Swagger Docs**: `http://localhost:8000/docs`

### Option B: Local Python & Node Development

1. Ensure PostgreSQL (`localhost:5433`, DB `shramii_voice_agent`, user `shramii`) and MongoDB (`localhost:27017`) are running, with `.env` matching your connection URLs.
2. **Backend (migrations + FastAPI)**:
   ```bash
   cd backend
   python -m venv .venv
   # Windows: ..\.venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev -- --host 127.0.0.1 --port 5173
   ```

---

## 6. Running Automated Tests

All 8 mandatory assignment scenarios, LangGraph node/router unit tests, SQLAlchemy ORM/Alembic checks, RAG grounding, PostgreSQL multi-thread double-booking concurrency, and OWASP API/AI security checks (**35 backend Pytest tests**, **6 frontend Vitest tests**, and **1 Playwright E2E flow**) are verified:

```bash
# Backend lint + full Pytest suite
cd backend
ruff check app tests alembic
pytest -v

# Frontend TypeScript + Vitest component suite
cd ../frontend
npx tsc --noEmit
npm test

# End-to-End Playwright browser suite (with backend & frontend running)
cd ../e2e
npx playwright test --reporter=list
```

| Case | Scenario | Verified Behavior |
|---|---|---|
| **1** | Press `7` | Saves `wrong_key`, prompts valid options (`1`, `2`, `3`), allows retry (`1`) |
| **2** | No Answer | Saves `no_answer`, stops before detail collection, locks no technician slot |
| **3** | Press `1`, then `"Actually, I will not be home."` | Removes confirmed status, transitions to `rescheduled` / clarification |
| **4** | `"Come sometime after lunch, maybe."` | Detects ambiguous time, leaves `preferred_time_slot` empty, requests clarification / human review |
| **5** | Requests `10:00-12:00` (already full across T001–T003) | Refuses double booking, returns alternative available slots and waiting-list enrollment |
| **6** | Reports burning smell / smoke | Marks `urgency="urgent"`, gives safe power-off advice without diagnosing, immediate human handoff |
| **7** | Asks `"How much will the repair cost?"` | Responds `"I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."` and creates human handoff |
| **8** | `"Do not call me again."` | Sets `dnd_opt_out=True` (`do_not_call`) and blocks future outbound call attempts |

---

## 7. LangSmith & Documentation

- Configure `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY`, `LANGCHAIN_ENDPOINT=https://api.smith.langchain.com`, and `LANGCHAIN_PROJECT=shramii-voice-ai-agent` in `.env` (restart Uvicorn after updating `.env`).
- See [`docs/demo_script.md`](docs/demo_script.md) for verifying LangSmith cloud authentication and generating the two required traces (one successful confirmation & assignment, one burning-smell urgent escalation).
- See [`docs/integration_design.md`](docs/integration_design.md) for the one-page booking-platform integration architecture.
