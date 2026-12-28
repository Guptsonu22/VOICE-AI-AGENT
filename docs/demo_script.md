# 3-Minute Demo Video Script & LangSmith Tracing Guide

## 0. Pre-Recording Checklist (30 Seconds Before Recording)
1. Ensure PostgreSQL (`5433`), MongoDB (`27017`), FastAPI (`http://127.0.0.1:8000`), and Vite (`http://127.0.0.1:5173`) are running.
2. Open `http://127.0.0.1:5173/` and click **Reset Demo Data (10 / 3 / 4)** in the left sidebar.
3. Confirm the Overview KPIs show **Total Appointments = 10**, **Active Technicians = 3**, **Waiting List = 4**, **PG UP**, and **MONGO UP**.

## 1. 3-Minute Video Script (Time-Boxed Narration & Live Click Flow)

### 0:00 – 0:30 | Problem & Overview Dashboard
- **Screen**: Open `http://127.0.0.1:5173/`. Click **Reset Demo Data (10 / 3 / 4)**.
- **Say**: *"Home appliance repair teams lose technician hours when customers aren't home or haven't confirmed. Here on the Overview dashboard—backed live by PostgreSQL and MongoDB—we have 10 appointments scheduled tomorrow, 3 technicians (`T001`–`T003`), and 4 waiting-list customers."*

### 0:30 – 1:15 | Agent 1: Calling Agent & Edge Cases
- **Screen**: Open **Calling Agent**, select `C001 (Priya Sharma)`, click **Start Simulated Outbound Call**.
- **Say**: *"Agent 1 greets with the exact IVR prompt: Press 1 to confirm, 2 to cancel, or 3 to reschedule."*
- **Click**: **Wrong Key (7) • Case 1** -> show `"Invalid option '7'..."` saved to `call_responses` while allowing retry.
- **Click**: **Press 1 • Confirm**, then click **Continue to Detail Agent**.

### 1:15 – 2:00 | Agent 2: Multilingual Detail Collection, Ambiguity & Safety
- **Screen**: In **Detail Extraction**:
  1. Click **Case 4: Ambiguous Time** (`"Come sometime after lunch, maybe..."`) -> show `missing_fields: ["preferred_time_slot"]`, `Needs Clarification`, and zero locked slots.
  2. Switch to `C003` and click **Case 6: Burning Smell** -> show `urgency: "urgent"`, safe switch-off & unplug instruction without remote diagnosis, and immediate `Human Handoff` creation.
  3. *(Optional)* Switch to `C002` and click **Hinglish** preset -> show clean Pydantic JSON extraction and technician assignment.

### 2:00 – 2:30 | Agent 3: Conflict-Free Scheduling & Waiting-List Backfill
- **Screen**: Open **Tech Scheduling**.
- **Click**: Select `10:00-12:00` (marked `FULL`) and click **Run Decision Assign** -> show double-booking prevention and alternative slot suggestions (`Case 5`).
- **Say**: *"Our PostgreSQL partial unique index prevents double booking at the database layer. Now if `C005` cancels (`Press 2`), `T001`'s `10:00-12:00` slot opens and promotes waiting-list customer `W001 (Deepak Gupta)` automatically."*

### 2:30 – 3:00 | RAG Anti-Hallucination & System Monitoring
- **Screen**: Open **RAG Knowledge**, keep `"How much will the repair cost?"`, click **Ask RAG Agent** (`Case 7`).
- **Say**: *"Because exact repair costs aren't in our price list, the RAG agent refuses to guess: 'I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team.' and creates a human handoff."*
- **Screen**: Open **Human Handoff** (show urgent & pricing cards) -> open **System Monitor** (show LangGraph node pipeline traces, PostgreSQL grouped schedule query, MongoDB handoff query, and copyable trace UUIDs).

---

## 2. Generating Two Real LangSmith Traces (Successful vs Escalated)

When you have a LangSmith API key:

1. Add keys to `.env` (already included in `.env.example`; both modern `LANGSMITH_*` and legacy `LANGCHAIN_*` are supported):
   ```env
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=<your-langsmith-api-key>
   LANGSMITH_ENDPOINT=https://api.smith.langchain.com
   LANGSMITH_PROJECT=shramii-voice-ai-agent
   LANGSMITH_WORKSPACE_ID=                # required only for multi-workspace/org-scoped keys
   OPENAI_API_KEY=<your-openai-api-key>   # optional if using OpenAI LLM/Embeddings
   OPENAI_BASE_URL=                       # optional for OpenAI-compatible endpoints
   ```
   > **Auth & Permission Notes**:
   > - A **Tracing-Only (`lsv2_tr_...`)** key is **write-only** (`POST /runs` / `POST /runs/multipart`); it cannot read back traces via `GET /runs/<id>` or `GET /api/v1/sessions` (view traces directly in `https://smith.langchain.com`). If scoped to an organization/multi-workspace setup, set `LANGSMITH_WORKSPACE_ID=<workspace-uuid>`.
   > - To verify trace URLs programmatically via the LangSmith SDK (`client.read_run`), use a **Personal Access Token (`lsv2_pt_...`)** or a read+write **Service Key (`lsv2_sk_...`)** matching your browser URL's regional endpoint (`https://api.smith.langchain.com`, `https://aws.api.smith.langchain.com` if on `aws.smith.langchain.com`, `https://eu.api.smith.langchain.com`, or `https://apac.api.smith.langchain.com`).
   > - Also ensure the target project (`shramii-voice-ai-agent`) exists in your LangSmith workspace if project auto-creation is disabled for restricted keys, and restart Uvicorn after editing `.env`.
2. Restart the FastAPI backend cleanly so the live process picks up `.env`:
   ```powershell
   # From d:\VOICE AI AGENT\backend
   & "d:\VOICE AI AGENT\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Verify Cloud Auth Before Capturing Traces**:
   - Open `GET /api/monitoring/logs` (or **System Monitor** in the dashboard) and confirm `LANGCHAIN_TRACING_V2=true`, endpoint `https://api.smith.langchain.com`, and project `shramii-voice-ai-agent`.
   - Confirm `/api/v1/sessions` and `/runs/multipart` do not return `401`/`403` in Uvicorn logs.
4. **Trace 1 — Successful Confirmation & Technician Assignment**:
   - Click **Reset Demo Data (10 / 3 / 4)** (`POST /api/reset-demo-data`).
   - Start call for `C001` (`POST /api/calls/start`), press `1` (`POST /api/calls/simulate`), and submit complete details (`POST /api/details/collect`: `"My washing machine is not draining water. Near City Mall. 14:00-16:00 please."`).
   - Copy the returned `trace_id` from MongoDB / UI and inspect that run in `https://smith.langchain.com` -> Project `shramii-voice-ai-agent`.
5. **Trace 2 — Urgent Burning-Smell Escalation Interaction**:
   - For an active customer (e.g., `C003`, confirm with `1`, then submit `"There is a burning smell and smoke coming from my refrigerator!"` via `POST /api/details/collect`), triggering `urgency="urgent"` -> `human_handoff` -> `save_results`.
   - Copy the second returned `trace_id`, verify it in LangSmith project `shramii-voice-ai-agent`, and record both real trace URLs after visual verification.

> **Important**: Never fabricate LangSmith URLs before verifying HTTP `200/202` ingestion and run lookup against the LangSmith API. When cloud auth is unavailable, every execution still persists a unique UUID `trace_id` locally in MongoDB `agent_decision_logs`.

---

## 3. 20-Minute Technical Interview Review Checklist

- **LangGraph Architecture**: Walk through `AgentState` (`backend/app/models/state.py`) and conditional edges (`backend/app/graph/workflow.py`).
- **Dual Database Justification**: Why ACID slots & partial unique indexes (`uq_technician_slot_active`, `uq_appointment_active_slot`) live in PostgreSQL while transcripts/JSON/decision logs live in MongoDB.
- **Zero-Hallucination & Safety**: Explain regex + LLM guardrails for `burning smell` (Case 6) and unconfirmed pricing (Case 7).
- **One-Page Integration Design**: Present `docs/integration_design.md` (HMAC webhooks, `Idempotency-Key`, retries/DLQ, DB mapping).
