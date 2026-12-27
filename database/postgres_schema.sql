-- ==============================================================================
-- Shramii Voice AI Agent - PostgreSQL Schema
-- Stores transactional master data, call outcomes, conflict-free technician
-- schedules, waiting list queue, and human handoff audit records.
-- ==============================================================================

CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    phone VARCHAR(32) NOT NULL UNIQUE,
    address TEXT NOT NULL,
    address_landmark VARCHAR(255) NOT NULL,
    preferred_language VARCHAR(20) NOT NULL DEFAULT 'English',
    dnd_opt_out BOOLEAN NOT NULL DEFAULT FALSE,
    dnd_requested_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS technicians (
    technician_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    phone VARCHAR(32) NOT NULL UNIQUE,
    specialties JSONB NOT NULL DEFAULT '[]'::jsonb,
    service_zone VARCHAR(100) NOT NULL,
    max_daily_capacity INTEGER NOT NULL DEFAULT 5 CHECK (max_daily_capacity > 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id VARCHAR(20) PRIMARY KEY,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    appliance_type VARCHAR(80) NOT NULL,
    problem_description TEXT NOT NULL,
    scheduled_date DATE NOT NULL,
    preferred_time_slot VARCHAR(32) NULL,
    confirmed_time_slot VARCHAR(32) NULL,
    assigned_technician_id VARCHAR(20) NULL REFERENCES technicians(technician_id) ON DELETE SET NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'scheduled'
        CHECK (status IN (
            'scheduled',
            'confirmed',
            'assigned',
            'cancelled',
            'rescheduled',
            'waiting_list',
            'human_handoff',
            'no_answer',
            'do_not_call',
            'needs_clarification'
        )),
    urgency VARCHAR(16) NOT NULL DEFAULT 'normal'
        CHECK (urgency IN ('normal', 'high', 'urgent')),
    notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS waiting_list (
    waiting_id VARCHAR(20) PRIMARY KEY,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    appointment_id VARCHAR(20) NULL REFERENCES appointments(appointment_id) ON DELETE SET NULL,
    appliance_type VARCHAR(80) NOT NULL,
    problem_description TEXT NOT NULL,
    preferred_time_slot VARCHAR(32) NOT NULL,
    priority INTEGER NOT NULL CHECK (priority > 0),
    status VARCHAR(32) NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'promoted', 'cancelled', 'expired')),
    promoted_technician_id VARCHAR(20) NULL REFERENCES technicians(technician_id) ON DELETE SET NULL,
    promoted_time_slot VARCHAR(32) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS call_responses (
    id BIGSERIAL PRIMARY KEY,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    appointment_id VARCHAR(20) NOT NULL REFERENCES appointments(appointment_id) ON DELETE CASCADE,
    pressed_key VARCHAR(32) NULL,
    raw_input TEXT NULL,
    response_type VARCHAR(32) NOT NULL
        CHECK (response_type IN (
            'confirmed',
            'cancelled',
            'rescheduled',
            'wrong_key',
            'no_answer',
            'do_not_call',
            'faq_query',
            'detail_update',
            'clarification'
        )),
    call_status VARCHAR(32) NOT NULL,
    agent_message TEXT NOT NULL,
    language VARCHAR(20) NOT NULL DEFAULT 'English',
    trace_id VARCHAR(128) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS technician_schedules (
    id BIGSERIAL PRIMARY KEY,
    technician_id VARCHAR(20) NOT NULL REFERENCES technicians(technician_id) ON DELETE CASCADE,
    appointment_id VARCHAR(20) NOT NULL REFERENCES appointments(appointment_id) ON DELETE CASCADE,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    scheduled_date DATE NOT NULL,
    time_slot VARCHAR(32) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'booked'
        CHECK (status IN ('booked', 'completed', 'released')),
    assigned_reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS human_handoffs (
    handoff_id VARCHAR(32) PRIMARY KEY,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    appointment_id VARCHAR(20) NULL REFERENCES appointments(appointment_id) ON DELETE SET NULL,
    reason_category VARCHAR(40) NOT NULL
        CHECK (reason_category IN (
            'urgent_safety',
            'unclear_details',
            'unknown_faq_pricing',
            'dnd_request',
            'slot_conflict',
            'customer_request'
        )),
    urgency VARCHAR(16) NOT NULL DEFAULT 'normal'
        CHECK (urgency IN ('normal', 'high', 'urgent')),
    decision_reason TEXT NOT NULL,
    review_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (review_status IN ('pending', 'in_review', 'resolved', 'dismissed')),
    resolution_notes TEXT NULL,
    trace_id VARCHAR(128) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ==============================================================================
-- Indexes & Double-Booking Prevention Constraints
-- ==============================================================================

-- Database-level guarantee: same technician cannot be double-booked in the same slot on the same date.
CREATE UNIQUE INDEX IF NOT EXISTS uq_technician_slot_active
    ON technician_schedules (technician_id, scheduled_date, time_slot)
    WHERE status = 'booked';

-- Database-level guarantee: an appointment cannot hold two active technician slots simultaneously.
CREATE UNIQUE INDEX IF NOT EXISTS uq_appointment_active_slot
    ON technician_schedules (appointment_id)
    WHERE status = 'booked';

CREATE INDEX IF NOT EXISTS idx_appointments_customer ON appointments (customer_id);
CREATE INDEX IF NOT EXISTS idx_appointments_status_date ON appointments (status, scheduled_date);
CREATE INDEX IF NOT EXISTS idx_waiting_list_status_priority ON waiting_list (status, priority);
CREATE INDEX IF NOT EXISTS idx_call_responses_customer_created ON call_responses (customer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_human_handoffs_status_urgency ON human_handoffs (review_status, urgency, created_at DESC);

-- ==============================================================================
-- Required Demo Query: Tomorrow's Schedule Grouped by Technician
-- ==============================================================================
-- SELECT
--     t.technician_id,
--     t.name AS technician_name,
--     t.service_zone,
--     COUNT(ts.id) FILTER (WHERE ts.status = 'booked') AS booked_slots,
--     t.max_daily_capacity,
--     COALESCE(
--         JSON_AGG(
--             JSON_BUILD_OBJECT(
--                 'time_slot', ts.time_slot,
--                 'appointment_id', a.appointment_id,
--                 'customer_id', c.customer_id,
--                 'customer_name', c.name,
--                 'appliance_type', a.appliance_type,
--                 'problem_description', a.problem_description,
--                 'address_landmark', c.address_landmark,
--                 'appointment_status', a.status,
--                 'assigned_reason', ts.assigned_reason
--             ) ORDER BY ts.time_slot
--         ) FILTER (WHERE ts.id IS NOT NULL AND ts.status = 'booked'),
--         '[]'::json
--     ) AS schedule
-- FROM technicians t
-- LEFT JOIN technician_schedules ts
--     ON ts.technician_id = t.technician_id
--     AND ts.scheduled_date = CURRENT_DATE + INTERVAL '1 day'
--     AND ts.status = 'booked'
-- LEFT JOIN appointments a ON a.appointment_id = ts.appointment_id
-- LEFT JOIN customers c ON c.customer_id = ts.customer_id
-- GROUP BY t.technician_id, t.name, t.service_zone, t.max_daily_capacity
-- ORDER BY t.technician_id;
