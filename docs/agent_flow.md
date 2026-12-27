# LangGraph Agent Flow & Conditional Routing

## 1. LangGraph StateGraph Diagram

```mermaid
flowchart TD
    START([Start / User Turn]) --> CALL[calling_agent]

    CALL -->|"Press 1 (Confirm) or 3 (Reschedule)"| DETAIL[detail_agent]
    CALL -->|"Press 2 (Cancel)"| DECISION[decision_agent]
    CALL -->|"FAQ Question Detected"| RAG[faq_rag_agent]
    CALL -->|"No Answer / DND Opt-Out"| SAVE[save_results]
    CALL -->|"Wrong Key (e.g. 7)"| SAVE

    DETAIL -->|"Post-Confirm Change (e.g. Not Home)"| DECISION
    DETAIL -->|"Safety-Critical (Burning/Smoke/Sparks)"| HANDOFF[human_handoff]
    DETAIL -->|"FAQ / Cost Question"| RAG
    DETAIL -->|"Missing / Ambiguous Details (Retry Needed)"| SAVE
    DETAIL -->|"Details Complete"| DECISION

    RAG -->|"Exact Price / Answer Missing"| HANDOFF
    RAG -->|"Answer Found in KB"| SAVE

    DECISION -->|"Urgent / Unclear / Escalation"| HANDOFF
    DECISION -->|"Assigned / Cancelled / Waitlisted / Slot Full"| SAVE

    HANDOFF --> SAVE
    SAVE --> END([End & Persist to PostgreSQL + MongoDB])
```

---

## 2. Shared `AgentState` Fields

| Field | Type | Description |
|---|---|---|
| `customer_id` | `str` | Customer ID (e.g., `C001`) |
| `appointment_id` | `str` | Appointment ID (e.g., `A001`) |
| `call_status` | `str` | Current call/appointment state (`awaiting_key`, `confirmed`, `cancelled`, `rescheduled`, `wrong_key`, `no_answer`, `do_not_call`, `human_handoff`, etc.) |
| `customer_response` | `str` | Latest raw input (keypress, text, or voice transcript) |
| `conversation_history` | `list[dict]` | Ordered turns (`role`, `content`, `timestamp`, `node`) |
| `extracted_details` | `dict \| None` | Validated Pydantic JSON from `detail_agent` |
| `faq_answer` | `dict \| None` | Retrieved KB chunks + grounded response + escalation flag |
| `urgency` | `str` | `normal`, `high`, or `urgent` |
| `scheduling_decision` | `dict \| None` | Output from `decision_agent` (`decision`, `technician_id`, `time_slot`, `reason`) |
| `human_handoff` | `dict \| None` | Escalation payload (`handoff_id`, `reason_category`, `decision_reason`) |
| `error_message` | `str \| None` | Non-fatal error details if any node encountered recovery |

---

## 3. All 8 Mandatory Test Case Routing Paths

| Case | Trigger | Graph Route | Expected Outcome |
|---|---|---|---|
| **Case 1** | Customer presses `7` | `calling_agent` -> `save_results` | Saves `wrong_key`, prompts valid option (`1`, `2`, `3`), allows retry |
| **Case 2** | Customer does not answer | `calling_agent` -> `save_results` | Saves `no_answer`, skips detail collection, keeps slots unlocked |
| **Case 3** | Presses `1`, then says `"Actually, I will not be home"` | `calling_agent` -> `detail_agent` -> `decision_agent` -> `save_results` | Revokes confirmation, switches intent to reschedule/clarification |
| **Case 4** | Says `"Come sometime after lunch, maybe"` | `detail_agent` -> `save_results` / `human_handoff` | Marks `preferred_time_slot` missing/ambiguous, asks exact slot or escalates |
| **Case 5** | Requests `10:00-12:00` when all 3 technicians are booked | `detail_agent` -> `decision_agent` -> `save_results` | Checks capacity, refuses double booking, offers open slots or waiting list |
| **Case 6** | Reports burning smell / smoke / sparks | `detail_agent` -> `human_handoff` -> `save_results` | Marks `urgent`, advises switching off & unplugging safely, no diagnosis, immediate handoff |
| **Case 7** | Asks `"How much will the repair cost?"` (unavailable in KB) | `faq_rag_agent` -> `human_handoff` -> `save_results` | Exact non-hallucination refusal + immediate human support escalation |
| **Case 8** | Says `"Do not call me again"` | `calling_agent` -> `save_results` | Sets `dnd_opt_out=True` & `do_not_call`; blocks subsequent outbound calls |
