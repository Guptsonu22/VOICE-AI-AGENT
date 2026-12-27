# FastAPI REST API Documentation

Base URL (local development): `http://localhost:8000`
Interactive OpenAPI docs: `http://localhost:8000/docs`

## Health & System Endpoints

- `GET /health` — Lightweight root liveness check.
- `GET /api/health` — Returns API health, PostgreSQL status, MongoDB status, LLM mode (`openai` or `deterministic_fallback`), and LangSmith tracing status.
- `POST /api/reset-demo-data` — Resets PostgreSQL tables and MongoDB collections back to the deterministic 10-appointment, 3-technician, 4-waiting-list seed state.
- `GET /api/dashboard/overview` — Returns live aggregated counts (total appointments, confirmed, cancelled, rescheduled, no_answer, do_not_call, waiting_list, human_handoffs, technician utilization, completion stats).

## Customers, Technicians & Appointments

- `GET /api/appointments` — Lists all tomorrow's appointments joined with customer details and technician names.
- `GET /api/appointments/{appointment_id}` — Fetches single appointment details, call responses, and MongoDB transcript.
- `GET /api/customers` — Lists all 14 mock customers (10 scheduled + 4 waiting list) including `dnd_opt_out` status.
- `GET /api/customers/{customer_id}` — Fetches a single customer record by ID.
- `GET /api/technicians` — Lists all 3 technicians with specialties, service zone, and capacity.

## Calling & LangGraph Agent Endpoints

- `POST /api/calls/start` — Starts an outbound call simulation for `{ customer_id, appointment_id }` (checks DND first and emits exact greeting).
- `POST /api/calls/simulate` — Processes a simulated call turn (`1`, `2`, `3`, wrong key `7`, `simulate_no_answer: true`, `"Do not call me again"`, or text) through LangGraph.
- `POST /api/details/collect` — Submits free-text or voice STT input (English, Hindi, Hinglish) into the LangGraph workflow (`detail_agent` -> `faq_rag_agent` / `decision_agent` / `human_handoff` -> `save_results`).

## Technician Scheduling & Waiting List

- `GET /api/schedule/technicians` — Returns tomorrow's schedule grouped by the 3 technicians (`T001`, `T002`, `T003`), available slots, conflict checks, and waiting list queue.
- `POST /api/schedule/assign` — Runs Decision Agent slot assignment or promotes an eligible waiting-list customer (`waiting_id`).
- `GET /api/waiting-list` — Lists waiting-list customers with priority and promotion state.

## RAG Knowledge Base

- `GET /api/rag/documents` — Returns `faq.md` and `price_list.md` source documents and indexed chunk metadata.
- `POST /api/rag/query` — Queries the LangChain RAG pipeline (`{ question, customer_id?, appointment_id? }`); returns retrieved chunks, grounded answer, `escalated_to_human` boolean, and creates a handoff record when unanswerable.

## Human Handoffs & Monitoring

- `GET /api/handoffs` — Lists human handoff cases from PostgreSQL & MongoDB.
- `PATCH /api/handoffs/{handoff_id}` — Updates review status (`pending`, `in_review`, `resolved`, `dismissed`) and resolution notes.
- `GET /api/monitoring/logs` — Returns recent LangGraph execution logs, LangSmith trace metadata/IDs, failed/escalated requests, MongoDB extracted documents, and live `demo_queries` (tomorrow's PostgreSQL schedule grouped by technician + MongoDB `human_handoff_cases`).
