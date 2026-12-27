# System Architecture & Database Design

## 1. High-Level Architecture

The **Shramii Voice AI Agent System** automates pre-visit confirmation, structured repair intake, grounded FAQ responses, and conflict-free technician scheduling for home appliance repairs.

```mermaid
flowchart TB
    UI["React + TypeScript + Tailwind Dashboard\n(7 Operational Views + Web Speech STT/TTS)"]
    API["FastAPI Backend\n(REST APIs + Pydantic Validation)"]
    LG["LangGraph StateGraph\n(calling -> detail / faq_rag -> decision / handoff -> save)"]
    LLM["Configurable LLM + Fallback Engine\n(ChatOpenAI Structured Output / Deterministic Multilingual NLP)"]
    RAG["LangChain RAG Retriever\n(faq.md + price_list.md -> Chunking -> Vector Cosine Search)"]
    LS["LangSmith Tracing\n(LANGCHAIN_TRACING_V2 + Callback Trace Logs)"]
    PG[("PostgreSQL\nACID Scheduling & Master Records")]
    MG[("MongoDB\nTranscripts, Extracted JSON & Execution Logs")]

    UI <-->|"HTTP / JSON"| API
    API --> LG
    LG --> LLM
    LG --> RAG
    LG -.->|"Run Metadata & Spans"| LS
    API --> PG
    API --> MG
    LG --> PG
    LG --> MG
```

---

## 2. Why Dual Databases? (PostgreSQL vs MongoDB)

### PostgreSQL (Relational, Transactional State)
Stored in PostgreSQL (`customers`, `technicians`, `appointments`, `waiting_list`, `call_responses`, `technician_schedules`, `human_handoffs`):
- **ACID Guarantees & Double-Booking Prevention**: Scheduling 3 technicians across 10+ appointments and 4 waiting-list promotions requires strict relational integrity and atomic locks. PostgreSQL partial unique indexes (`uq_technician_slot_active`, `uq_appointment_active_slot`) enforce at the storage layer that two customers can never receive the same `(technician_id, scheduled_date, time_slot)`.
- **Referential Integrity**: Foreign keys connect customers, appointments, technicians, waiting-list entries, and human handoffs so orphaned schedules cannot exist.
- **Analytical SQL Grouping**: Operations teams query tomorrow's schedule grouped by technician with exact capacity counts.

### MongoDB (Flexible, Document-Oriented Conversation & Telemetry State)
Stored in MongoDB (`call_transcripts`, `extracted_customer_details`, `agent_decision_logs`, `human_handoff_cases`):
- **Variable-Length Multi-Turn Transcripts**: Call simulations generate nested, variable-length message arrays (English, Hindi, Hinglish, DTMF key presses, STT transcripts, agent replies) that map naturally to nested BSON documents without rigid join tables.
- **Schema Evolution for AI Extractions**: Structured JSON extractions (`missing_fields`, confidence scores, raw utterances, language tags, safety flags) and LangGraph node execution traces evolve rapidly as prompts and agents improve.
- **Full Audit Snapshots for Human Handoffs**: When an urgent or ambiguous case is escalated, `human_handoff_cases` embeds the conversation snapshot alongside the decision reason so support agents get immediate full context in a single document read.

---

## 3. Resilience & LLM Fallback Mode

- **With `OPENAI_API_KEY` set**: LangChain `ChatOpenAI` uses `.with_structured_output(ExtractedRepairDetails)` for extraction and grounded `ChatPromptTemplate` for RAG Q&A, while `OpenAIEmbeddings` indexes KB chunks.
- **Without `OPENAI_API_KEY` (Local / Offline Demo Mode)**: A deterministic multilingual NLP engine handles English, Hindi (Devanagari), and Hinglish detail extraction, safety-keyword detection, and TF-IDF cosine vector retrieval over LangChain `Document` chunks—preserving identical Pydantic validation, LangGraph routing, database writes, and edge-case guarantees.
