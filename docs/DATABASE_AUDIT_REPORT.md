# Database Audit Report (PostgreSQL & MongoDB)

**Target:** `backend/app/models/db_models.py`, `backend/app/database/postgres.py`, `backend/app/database/mongodb.py`, `database/postgres_schema.sql`, `database/seed_data.sql`, `database/mongodb_examples.js`  
**Verified Engines:** PostgreSQL `18.3` (`127.0.0.1:5433`) and MongoDB (`127.0.0.1:27017`)

---

## 1. PostgreSQL Audit

### Schema, Migrations & Constraints
- **7 Tables Verified**: `customers`, `technicians`, `appointments`, `waiting_list`, `call_responses`, `technician_schedules`, `human_handoffs`.
- **Referential Integrity & Check Constraints**: Verified foreign keys, `ON DELETE CASCADE` / `SET NULL` behaviors, and check constraints on `max_daily_capacity > 0`, `priority > 0`, `appointments.status`, `waiting_list.status`, `call_responses.response_type`, `technician_schedules.status`, and `human_handoffs` enums.
- **Alembic Schema Alignment**: `python -m alembic check` exited `0` (`No new upgrade operations detected.`), proving SQLAlchemy ORM models match live PostgreSQL DDL with zero drift.

### Concurrency & Double-Booking Verification
- **Storage-Layer Partial Unique Indexes**:
  - `uq_technician_slot_active`: `UNIQUE (technician_id, scheduled_date, time_slot) WHERE status = 'booked'`
  - `uq_appointment_active_slot`: `UNIQUE (appointment_id) WHERE status = 'booked'`
- **Transaction Serialization**: `book_technician_slot_tx` and `cancel_and_promote_waitlist_tx` execute inside `with conn.transaction():` using `SELECT ... FOR UPDATE` row locks on `technicians` and active `technician_schedules`, plus fallback `psycopg.errors.UniqueViolation` handling.
- **Multi-Threaded Concurrency Test (`test_concurrent_double_booking_threads_prevented`)**:
  - Synchronized two threads via `threading.Barrier(2)` invoking `book_technician_slot_tx` simultaneously for `(T001, tomorrow, 14:00-16:00)` on distinct appointments `A001` and `A002`.
  - **Result**: **PASS** — exactly `1` thread succeeded (`booked=True`), `1` returned conflict (`booked=False`), DB held exactly `1` active row for `(T001, 14:00-16:00)`, and `GET /api/schedule/technicians` reported `conflicts_detected == 0`.
- **Bug Found & Fixed (`BUG-02`)**: `create_human_handoff` previously used 1-second timestamp keys (`HH-YYYYMMDDHHMMSS-<customer_id>`), risking PK collision on rapid bursts. Fixed by appending `-{uuid4().hex[:6].upper()}`; verified by `test_rapid_handoff_ids_do_not_collide` creating `5 / 5` distinct IDs rapidly with `0` `UniqueViolation` errors.

---

## 2. MongoDB Audit

### Collections & Indexes
- **4 Collections Verified**: `call_transcripts`, `extracted_customer_details`, `agent_decision_logs`, `human_handoff_cases`.
- **Indexes**: Verified compound descending timestamp indexes (`(customer_id, updated_at DESC)`, `(customer_id, created_at DESC)`, `(decision, created_at DESC)`, `(review_status, urgency, created_at DESC)`) and unique index on `handoff_id`.
- **Assignment Query Verification**: `test_monitoring_exposes_demo_sql_and_mongodb_queries` and `GET /api/monitoring/logs` verified both the tomorrow grouped-schedule SQL query and the MongoDB human-handoff query execute cleanly against seeded & mutated records.

### Dual-Database Consistency Boundary
- PostgreSQL and MongoDB do **not** participate in distributed two-phase commit (`2PC`). PostgreSQL commits ACID scheduling mutations first inside `save_results_node`, and MongoDB persists conversation transcripts, extracted JSON, decision logs, and handoff snapshots in an explicit error-handled block so logging degradation cannot corrupt transactional slot integrity.
