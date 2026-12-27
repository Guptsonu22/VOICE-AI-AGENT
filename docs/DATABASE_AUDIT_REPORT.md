# Database Audit Report (PostgreSQL & MongoDB)

## 1. PostgreSQL Audit (`backend/app/models/db_models.py`, `backend/app/database/postgres.py`, `database/postgres_schema.sql`)

### Schema & Integrity Verification
- **7 Tables Verified**: `customers`, `technicians`, `appointments`, `waiting_list`, `call_responses`, `technician_schedules`, `human_handoffs`.
- **Primary & Foreign Keys**: All relational links use explicit FKs (`ON DELETE CASCADE` for child responses/schedules/handoffs, `ON DELETE SET NULL` for optional technician/appointment pointers).
- **Check Constraints**: Validated `max_daily_capacity > 0`, `priority > 0`, `appointments.status`, `appointments.urgency`, `waiting_list.status`, `call_responses.response_type`, `technician_schedules.status`, and `human_handoffs` category/urgency/review enums.
- **Alembic Drift Check**: `alembic check` returned `No new upgrade operations detected.` confirming 100% alignment between SQLAlchemy ORM models and live PostgreSQL 18 schema.

### Double-Booking Prevention & Concurrency
- **Storage-Layer Constraints**:
  - `uq_technician_slot_active`: `UNIQUE (technician_id, scheduled_date, time_slot) WHERE status = 'booked'`
  - `uq_appointment_active_slot`: `UNIQUE (appointment_id) WHERE status = 'booked'`
- **Transaction Isolation**: `book_technician_slot_tx` and `cancel_and_promote_waitlist_tx` wrap reads and inserts inside `with conn.transaction():` and lock active technician/schedule rows using `SELECT ... FOR UPDATE`, catching `psycopg.errors.UniqueViolation` gracefully.
- **Bug Found & Fixed (`BUG-02`)**: `create_human_handoff` previously generated `handoff_id` with 1-second timestamp granularity (`YYYYMMDDHHMMSS-customer_id`), causing a `UniqueViolation` crash if two escalations fired for the same customer within 1 second. Fixed by appending a 6-character random UUID hex suffix (`-{uuid4().hex[:6].upper()}`).

## 2. MongoDB Audit (`backend/app/database/mongodb.py`, `database/mongodb_examples.js`)

### Collections & Indexes Verified
- **4 Collections**: `call_transcripts`, `extracted_customer_details`, `agent_decision_logs`, `human_handoff_cases`.
- **Indexes**: Compound indexes on `(customer_id, updated_at DESC)`, `(customer_id, created_at DESC)`, `(decision, created_at DESC)`, `(review_status, urgency, created_at DESC)`, and unique index on `handoff_id`.
- **Consistency & Failure Boundaries**:
  - Note: PostgreSQL and MongoDB do **not** share a distributed 2PC transaction; PostgreSQL commits ACID scheduling mutations first, and MongoDB persists conversation transcripts, extracted JSON, and decision logs inside `save_results_node` with exception capture (`error_message` recorded on failure without corrupting PostgreSQL schedule integrity).
