# Integration Design: Plugging Voice AI Confirmation into an Existing Booking Platform

## End-to-End Integration Architecture

```mermaid
flowchart LR
    BP["Existing Booking Platform\n(CRM / Dispatch Portal)"]
    API["REST API Gateway\n(Auth + Idempotency)"]
    WH["Webhook Dispatcher\n(HMAC-Signed Events)"]
    LG["LangGraph Voice AI System\n(Calling -> Detail/RAG -> Decision)"]
    PG[("PostgreSQL\nAppointments, Schedules,\nWaiting List, Constraints")]
    MG[("MongoDB\nTranscripts, Extracted JSON,\nAgent Decision Logs")]
    SCHED["Technician Scheduling\n(3 Technicians, Conflict-Free)"]
    HS["Human Support Queue\n(Urgent / Unclear / Unknown Cost)"]

    BP -->|"POST /api/v1/webhooks/booking-events\n(T-24h Batch or Single Visit)"| API
    API -->|"Validate & Enqueue"| LG
    LG -->|"Transactional Lock + Slot Write"| PG
    LG -->|"Transcript & Structured JSON"| MG
    LG -->|"Confirmed / Rescheduled / Promoted"| SCHED
    LG -->|"Safety / Ambiguous / Unknown Price"| HS
    SCHED -->|"Webhook: slot.assigned / waitlist.promoted"| WH
    HS -->|"Webhook: handoff.created"| WH
    WH -->|"HTTPS Callback + Retry"| BP
```

---

## 1. Integration Flow Overview

1. **Booking Platform -> REST API**: At T-24 hours before tomorrow's repair visits, the booking platform sends scheduled visits (or triggers confirmation) via authenticated REST calls.
2. **LangGraph Agent System**: Orchestrates Calling Agent (IVR key/DND check), Detail Collection Agent (Hindi/English/Hinglish structured extraction), RAG FAQ Agent (strict KB grounding), and Decision Agent (slot conflict check & waiting-list backfill).
3. **Dual Persistence**: PostgreSQL guarantees ACID scheduling without double booking; MongoDB captures full transcripts, extracted JSON, and execution traces.
4. **Outbound Webhooks -> Booking Platform & Human Support**: Status transitions emit signed webhook callbacks back to the booking platform and escalate urgent/unclear cases to support agents.

---

## 2. API Endpoints & Contracts

| Direction | Method & Path | Purpose |
|---|---|---|
| Platform -> Voice AI | `POST /api/calls/simulate` | Trigger outbound confirmation turn for an appointment |
| Platform -> Voice AI | `POST /api/details/collect` | Submit customer text/STT message for extraction & decision |
| Platform -> Voice AI | `POST /api/schedule/assign` | Run conflict-free technician assignment or waitlist backfill |
| Voice AI -> Platform | `POST <PLATFORM_WEBHOOK_URL>` | Push final outcome (`slot.assigned`, `handoff.created`, etc.) |

### Sample Request (`POST /api/calls/simulate`)
```json
{
  "customer_id": "C001",
  "appointment_id": "A001",
  "customer_input": "1",
  "simulate_no_answer": false,
  "idempotency_key": "evt_20261227_A001_attempt1"
}
```

### Sample Response (`200 OK`)
```json
{
  "customer_id": "C001",
  "appointment_id": "A001",
  "call_status": "confirmed",
  "agent_message": "Thank you for confirming! Please tell me your appliance problem, address landmark, and preferred time slot.",
  "next_node": "detail_agent",
  "trace_id": "7f3c9b14-4d2c-4c3a-92fd-810e7ab0c401"
}
```

---

## 3. Outbound Webhook Events

| Event Name | Trigger | Payload Summary |
|---|---|---|
| `call.completed` | Customer confirms, cancels, DND, or `no_answer` | `customer_id`, `appointment_id`, `call_status`, `dnd_opt_out` |
| `slot.assigned` | Technician slot locked in PostgreSQL | `appointment_id`, `technician_id`, `time_slot`, `reason` |
| `waitlist.promoted` | Cancelled slot reallocated to waiting list | `waiting_id`, `customer_id`, `technician_id`, `time_slot` |
| `handoff.created` | Urgent safety, unclear time, or unknown pricing | `handoff_id`, `reason_category`, `urgency`, `decision_reason` |

---

## 4. Database Mapping

| Booking Platform Entity | PostgreSQL Table | MongoDB Collection |
|---|---|---|
| Customer Profile & DND | `customers` | `call_transcripts` (`customer_id`) |
| Tomorrow's Repair Order | `appointments` | `extracted_customer_details` |
| Technician Roster & Shifts | `technicians`, `technician_schedules` | `agent_decision_logs` |
| Queue & Escalations | `waiting_list`, `human_handoffs` | `human_handoff_cases` |

---

## 5. Security, Reliability & Duplicate-Booking Safeguards

- **Authentication**: Platform-to-Agent calls require `Authorization: Bearer <JWT>` or `X-API-Key`; outbound webhooks include `X-Shramii-Signature: sha256=<HMAC>` signed with a shared webhook secret and `X-Shramii-Timestamp` (reject >5 min clock skew).
- **Idempotency**: Every inbound call/webhook carries `Idempotency-Key` / `event_id`. Duplicate deliveries within 24 hours return the cached outcome without re-dialing the customer or re-running scheduling mutations.
- **Retry Mechanisms**: Failed outbound webhooks retry with exponential backoff (`5s`, `30s`, `2m`, `10m`, max 5 attempts) before moving to a Dead Letter Queue (DLQ) alert for operations review.
- **Failure Handling**:
  - *LLM Provider Timeout / Rate Limit*: Fall back to deterministic multilingual rule/regex extractor or escalate safely to `human_handoff` rather than dropping the customer.
  - *DND Compliance*: Checked before initiating every call (`customers.dnd_opt_out = TRUE` short-circuits outbound calls immediately).
  - *RAG Missing Answer*: Never hallucinates prices; responds with standard escalation message and creates a `human_handoffs` ticket.
- **Duplicate Booking Prevention**:
  - Application layer runs inside an ACID PostgreSQL transaction (`BEGIN ... SELECT ... FOR UPDATE`).
  - Database enforces partial unique indexes:
    - `CREATE UNIQUE INDEX uq_technician_slot_active ON technician_schedules (technician_id, scheduled_date, time_slot) WHERE status = 'booked';`
    - `CREATE UNIQUE INDEX uq_appointment_active_slot ON technician_schedules (appointment_id) WHERE status = 'booked';`
  - Concurrent booking attempts receive PostgreSQL `UniqueViolation`, roll back cleanly, and offer the next available slot or waiting-list enrollment.
