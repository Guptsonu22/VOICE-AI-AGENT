-- ==============================================================================
-- Shramii Voice AI Agent - Deterministic Seed Data
-- 10 original visits for tomorrow, 3 technicians, 4 waiting-list customers.
-- ==============================================================================

TRUNCATE TABLE
    human_handoffs,
    technician_schedules,
    call_responses,
    waiting_list,
    appointments,
    technicians,
    customers
RESTART IDENTITY CASCADE;

-- 3 Technicians
INSERT INTO technicians (technician_id, name, phone, specialties, service_zone, max_daily_capacity, active) VALUES
('T001', 'Rajesh Kumar', '+91-98110-10001', '["Washing Machine","Refrigerator","Dishwasher"]'::jsonb, 'North & Central', 5, TRUE),
('T002', 'Amit Verma', '+91-98110-10002', '["Air Conditioner","Microwave","Refrigerator"]'::jsonb, 'South & East', 5, TRUE),
('T003', 'Priya Nair', '+91-98110-10003', '["Washing Machine","Water Purifier","Microwave","Air Conditioner"]'::jsonb, 'West & Central', 5, TRUE);

-- 14 Customers (C001-C010 scheduled tomorrow, C011-C014 waiting list)
INSERT INTO customers (customer_id, name, phone, address, address_landmark, preferred_language, dnd_opt_out) VALUES
('C001', 'Priya Sharma', '+91-98201-00001', 'Flat 402, Lotus Residency, Sector 14', 'Near City Mall', 'English', FALSE),
('C002', 'Rahul Mehta', '+91-98201-00002', 'B-24, Pocket C, Sector 18', 'Near Sector 18 Metro Gate 2', 'Hinglish', FALSE),
('C003', 'Sunita Devi', '+91-98201-00003', 'House 19, Shanti Nagar Lane 3', 'Near Hanuman Mandir Chowk', 'Hindi', FALSE),
('C004', 'Vikram Joshi', '+91-98201-00004', '12/A, Gulmohar Enclave', 'Behind Green Park Market', 'English', FALSE),
('C005', 'Ananya Iyer', '+91-98201-00005', '301, Banyan Court, 100 Feet Road', 'Near Indiranagar BDA Complex', 'English', FALSE),
('C006', 'Rohit Kapoor', '+91-98201-00006', 'D-45, Saket District Enclave', 'Opposite Select Citywalk Mall', 'English', FALSE),
('C007', 'Neha Verma', '+91-98201-00007', '78, 4th Block, Koramangala', 'Near Sony World Signal', 'Hinglish', FALSE),
('C008', 'Suresh Nair', '+91-98201-00008', '804, Skyline Towers', 'Near MG Road Metro Pillar 42', 'English', FALSE),
('C009', 'Kavita Rao', '+91-98201-00009', 'F-112, Vikas Marg', 'Near Laxmi Nagar Metro Gate 1', 'Hindi', FALSE),
('C010', 'Arjun Malhotra', '+91-98201-00010', 'J-9, Rajouri Enclave', 'Near Rajouri Garden TDI Mall', 'English', FALSE),
('C011', 'Deepak Gupta', '+91-98201-00011', '22, Sarita Vihar Pocket K', 'Near Apollo Hospital Gate 2', 'Hinglish', FALSE),
('C012', 'Meera Krishnan', '+91-98201-00012', '56, Connaught Outer Lane', 'Near Central Park Gate 3', 'English', FALSE),
('C013', 'Farhan Ali', '+91-98201-00013', '14, Okhla Vihar Block B', 'Near Jamia Millia Metro Station', 'Hindi', FALSE),
('C014', 'Pooja Bansal', '+91-98201-00014', '903, Belvedere Park, Phase 2', 'Near DLF Cyberhub Entrance', 'English', FALSE);

-- 10 Original Appointments for Tomorrow
INSERT INTO appointments (
    appointment_id, customer_id, appliance_type, problem_description,
    scheduled_date, preferred_time_slot, confirmed_time_slot,
    assigned_technician_id, status, urgency, notes
) VALUES
('A001', 'C001', 'Washing Machine', 'Machine is not draining water properly after spin cycle', CURRENT_DATE + 1, '14:00-16:00', NULL, NULL, 'scheduled', 'normal', 'Scheduled for outbound confirmation call'),
('A002', 'C002', 'Air Conditioner', 'Split AC blowing warm air and outdoor unit fan is slow', CURRENT_DATE + 1, '12:00-14:00', NULL, NULL, 'scheduled', 'normal', 'Scheduled for outbound confirmation call'),
('A003', 'C003', 'Refrigerator', 'Fridge lower compartment not cooling', CURRENT_DATE + 1, '09:00-11:00', NULL, NULL, 'scheduled', 'normal', 'Scheduled for outbound confirmation call'),
('A004', 'C004', 'Microwave', 'Turntable rotates but food does not heat', CURRENT_DATE + 1, '16:00-18:00', NULL, NULL, 'scheduled', 'normal', 'Scheduled for outbound confirmation call'),
('A005', 'C005', 'Washing Machine', 'Front-load washer showing E18 drainage error', CURRENT_DATE + 1, '10:00-12:00', '10:00-12:00', 'T001', 'confirmed', 'normal', 'Pre-confirmed morning slot with T001'),
('A006', 'C006', 'Air Conditioner', 'Water dripping from indoor split unit', CURRENT_DATE + 1, '10:00-12:00', '10:00-12:00', 'T002', 'confirmed', 'normal', 'Pre-confirmed morning slot with T002'),
('A007', 'C007', 'Water Purifier', 'Low water flow and filter service alert', CURRENT_DATE + 1, '10:00-12:00', '10:00-12:00', 'T003', 'confirmed', 'normal', 'Pre-confirmed morning slot with T003'),
('A008', 'C008', 'Dishwasher', 'Dishes remain soapy and drain pump hums', CURRENT_DATE + 1, '14:00-16:00', NULL, NULL, 'no_answer', 'normal', 'Customer did not answer first confirmation attempt'),
('A009', 'C009', 'Refrigerator', 'Door gasket loose and mild frost inside', CURRENT_DATE + 1, '12:00-14:00', NULL, NULL, 'cancelled', 'normal', 'Cancelled by customer due to travel'),
('A010', 'C010', 'Microwave', 'Slight spark observed near power cord plug', CURRENT_DATE + 1, '16:00-18:00', NULL, NULL, 'human_handoff', 'urgent', 'Safety-critical spark report escalated to human support');

-- Pre-confirmed 10:00-12:00 slots (demonstrates full-slot conflict handling in Case 5)
INSERT INTO technician_schedules (technician_id, appointment_id, customer_id, scheduled_date, time_slot, status, assigned_reason) VALUES
('T001', 'A005', 'C005', CURRENT_DATE + 1, '10:00-12:00', 'booked', 'Appointment confirmed and specialist T001 assigned.'),
('T002', 'A006', 'C006', CURRENT_DATE + 1, '10:00-12:00', 'booked', 'Appointment confirmed and specialist T002 assigned.'),
('T003', 'A007', 'C007', CURRENT_DATE + 1, '10:00-12:00', 'booked', 'Appointment confirmed and specialist T003 assigned.');

-- 4 Waiting List Customers
INSERT INTO waiting_list (waiting_id, customer_id, appointment_id, appliance_type, problem_description, preferred_time_slot, priority, status) VALUES
('W001', 'C011', NULL, 'Washing Machine', 'Drum making loud thumping noise during spin cycle', '10:00-12:00', 1, 'waiting'),
('W002', 'C012', NULL, 'Air Conditioner', 'AC cooling stopped suddenly and display blinks', '10:00-12:00', 2, 'waiting'),
('W003', 'C013', NULL, 'Refrigerator', 'Freezer over-icing and water leaking onto kitchen floor', '12:00-14:00', 3, 'waiting'),
('W004', 'C014', NULL, 'Water Purifier', 'RO membrane replacement indicator blinking red', '16:00-18:00', 4, 'waiting');

-- Initial Call Responses & Handoff for Seeded Non-Pending Visits
INSERT INTO call_responses (customer_id, appointment_id, pressed_key, raw_input, response_type, call_status, agent_message, language) VALUES
('C005', 'A005', '1', '1', 'confirmed', 'confirmed', 'Thank you! Your Washing Machine visit is confirmed for tomorrow 10:00-12:00.', 'English'),
('C006', 'A006', '1', '1', 'confirmed', 'confirmed', 'Thank you! Your Air Conditioner visit is confirmed for tomorrow 10:00-12:00.', 'English'),
('C007', 'A007', '1', '1', 'confirmed', 'confirmed', 'Dhanyavaad! Kal 10:00-12:00 baje technician visit confirmed hai.', 'Hinglish'),
('C008', 'A008', NULL, 'no_answer', 'no_answer', 'no_answer', 'No answer recorded on outbound attempt. Slot remains unconfirmed.', 'English'),
('C009', 'A009', '2', '2', 'cancelled', 'cancelled', 'Your appointment has been cancelled. No cancellation fee applies.', 'Hindi'),
('C010', 'A010', '1', 'Slight spark observed near power cord plug', 'detail_update', 'human_handoff', 'Please switch off and unplug the microwave if safe. Connecting you to human support.', 'English');

INSERT INTO human_handoffs (handoff_id, customer_id, appointment_id, reason_category, urgency, decision_reason, review_status) VALUES
('HH-SEED-010', 'C010', 'A010', 'urgent_safety', 'urgent', 'Safety-critical electrical spark reported near microwave power cord; escalated immediately.', 'pending');

-- Verification query: Tomorrow's schedule grouped by technician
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
