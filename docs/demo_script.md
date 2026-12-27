# Demo Script & LangSmith Tracing Guide

## 1. Quick 3-Minute Demo Walkthrough

1. **Overview Dashboard (0:00–0:30)**
   - Open `http://localhost:5173`. Show live counts seeded from PostgreSQL: **10** scheduled visits, **3** technicians, **4** waiting-list customers, and **0** double-booked slots.
2. **Calling Agent Simulation (0:30–1:15)**
   - Select **C001 (Priya Sharma)** and click **Start Outbound Call**. Show the exact required greeting.
   - Demonstrate **Case 1 (Wrong Key `7`)**: system records `wrong_key` and prompts retry.
   - Press **1 (Confirm)** and switch to **Detail Collection**.
3. **Multilingual Detail Collection & Edge Cases (1:15–2:00)**
   - Enter Hindi/Hinglish/English details or test **Case 4** (`"Come sometime after lunch, maybe"`) to show ambiguous time clarification.
   - Test **Case 6** (`"There is a burning smell from my washing machine"`) on **C003**: immediate `urgent` classification, safety unplug instruction without diagnosing, and live appearance on **Human Handoff Dashboard**.
4. **Technician Scheduling & Waitlist Promotion (2:00–2:30)**
   - Open **Technician Scheduling**. Show `10:00-12:00` fully booked (`T001`, `T002`, `T003`).
   - Cancel **C005 (`A005`)** via Press `2` -> watch `T001` `10:00-12:00` immediately free up and promote **W001 (Deepak Gupta)** from the waiting list!
5. **RAG Grounding & Monitoring (2:30–3:00)**
   - Ask `"How much will the repair cost?"` (**Case 7**) in RAG Knowledge Base -> shows exact refusal `"I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."` and creates a human handoff.
   - Open **System Monitoring** to view LangGraph node traces, MongoDB logs, and LangSmith run IDs.

---

## 2. Generating Two Real LangSmith Traces (Successful vs Escalated)

When you have a valid LangSmith API key:

1. Set the following in `.env`:
   ```env
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_API_KEY=<your-langsmith-api-key>
   LANGCHAIN_PROJECT=shramii-voice-ai-agent
   ```
   *(Optional: also set `OPENAI_API_KEY=<your-openai-key>` to capture full LLM token spans inside each LangGraph node.)*

2. Restart the backend (`uvicorn app.main:app --reload`).

3. **Generate Trace 1 — Successful Confirmation & Assignment:**
   - Call `POST /api/reset-demo-data`.
   - Start call for `C001` (`POST /api/calls/start`), press `1` (`POST /api/calls/simulate`), then submit complete details (`POST /api/details/collect`):
     `"My washing machine is not draining water. Near City Mall. 14:00-16:00 please."`
   - Copy the returned `trace_id` and open `https://smith.langchain.com` -> Project `shramii-voice-ai-agent` -> filter by Run ID.

4. **Generate Trace 2 — Failed / Escalated Interaction (Safety or Unknown Pricing):**
   - For `C002`, submit `"There is a burning smell and smoke coming from the AC"` OR ask `"How much will the repair cost?"` via `POST /api/rag/query`.
   - Inspect the `human_handoff` branch trace in LangSmith under `shramii-voice-ai-agent` and share the two generated trace links.

> **Note:** Never fabricate LangSmith URLs before running with a live `LANGCHAIN_API_KEY`. Every run always records a real local UUID `trace_id` in MongoDB `agent_decision_logs` and returns it in the API response even when offline.
