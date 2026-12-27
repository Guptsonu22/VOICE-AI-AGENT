from __future__ import annotations

from fastapi.testclient import TestClient


def test_case_1_wrong_key_press_7_allows_retry(client: TestClient) -> None:
    """CASE 1: Customer presses 7 -> save wrong_key, ask for valid option, allow retry."""
    start = client.post("/api/calls/start", json={"customer_id": "C001"})
    assert start.status_code == 200
    assert "Press 1 to confirm, 2 to cancel, or 3 to reschedule." in start.json()["agent_message"]

    wrong = client.post(
        "/api/calls/simulate",
        json={"customer_id": "C001", "customer_input": "7"},
    )
    assert wrong.status_code == 200
    data = wrong.json()
    assert data["call_status"] == "wrong_key"
    assert "Invalid option '7'" in data["agent_message"]
    assert "Press 1" in data["agent_message"] or "press 1" in data["agent_message"]

    # Retry with valid key 1
    retry = client.post(
        "/api/calls/simulate",
        json={"customer_id": "C001", "customer_input": "1"},
    )
    assert retry.status_code == 200
    assert retry.json()["call_status"] == "confirmed"

    # Verify wrong_key persisted in call_responses
    detail = client.get("/api/appointments/A001").json()
    response_types = [r["response_type"] for r in detail["call_responses"]]
    assert "wrong_key" in response_types
    assert "confirmed" in response_types


def test_case_2_no_answer_stops_before_detail_collection(client: TestClient) -> None:
    """CASE 2: Customer does not answer -> save no_answer, do not proceed to detail collection."""
    client.post("/api/calls/start", json={"customer_id": "C002"})
    resp = client.post(
        "/api/calls/simulate",
        json={"customer_id": "C002", "simulate_no_answer": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["call_status"] == "no_answer"
    assert data["extracted_details"] is None
    assert data["scheduling_decision"]["decision"] == "no_answer"

    appt = client.get("/api/appointments/A002").json()["appointment"]
    assert appt["status"] == "no_answer"
    assert appt["assigned_technician_id"] is None


def test_case_3_confirm_then_actually_not_home(client: TestClient) -> None:
    """CASE 3: Customer presses 1, then says 'Actually, I will not be home.' -> do NOT keep confirmed."""
    client.post("/api/calls/start", json={"customer_id": "C001"})
    confirm = client.post("/api/calls/simulate", json={"customer_id": "C001", "customer_input": "1"})
    assert confirm.json()["call_status"] == "confirmed"

    follow = client.post(
        "/api/details/collect",
        json={"customer_id": "C001", "message": "Actually, I will not be home."},
    )
    assert follow.status_code == 200
    data = follow.json()
    assert data["call_status"] != "confirmed"
    assert data["call_status"] in {"rescheduled", "needs_clarification", "cancelled"}
    assert data["scheduling_decision"]["decision"] in {"rescheduled", "cancelled"}

    appt = client.get("/api/appointments/A001").json()["appointment"]
    assert appt["status"] != "confirmed"
    assert appt["assigned_technician_id"] is None


def test_case_4_ambiguous_time_after_lunch_maybe(client: TestClient) -> None:
    """CASE 4: Customer says 'Come sometime after lunch, maybe.' -> detect ambiguity, ask clarification / human review."""
    client.post("/api/calls/start", json={"customer_id": "C004"})
    client.post("/api/calls/simulate", json={"customer_id": "C004", "customer_input": "1"})

    resp = client.post(
        "/api/details/collect",
        json={
            "customer_id": "C004",
            "message": "Microwave is not heating near Green Park Market. Come sometime after lunch, maybe.",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["needs_clarification"] is True
    assert data["call_status"] in {"needs_clarification", "human_handoff"}
    assert data["extracted_details"] is not None
    assert data["extracted_details"]["preferred_time_slot"] == ""
    assert "preferred_time_slot" in data["extracted_details"]["missing_fields"]
    assert data["human_handoff"] is not None

    # No technician slot should be confirmed from the ambiguous statement
    appt = client.get("/api/appointments/A004").json()["appointment"]
    assert appt["assigned_technician_id"] is None

    # Customer clarifies exact slot -> should resolve and assign technician
    clarified = client.post(
        "/api/details/collect",
        json={"customer_id": "C004", "message": "Okay, 16:00-18:00 please."},
    )
    assert clarified.status_code == 200
    c_data = clarified.json()
    assert c_data["scheduling_decision"]["decision"] == "assigned"
    assert c_data["scheduling_decision"]["time_slot"] == "16:00-18:00"
    assert c_data["scheduling_decision"]["technician_id"] in {"T001", "T002", "T003"}


def test_case_5_slot_already_full_offers_alternatives_and_waitlist(client: TestClient) -> None:
    """CASE 5: Slot 10:00-12:00 is full across all 3 technicians -> offer alternatives or waiting list."""
    client.post("/api/calls/start", json={"customer_id": "C001"})
    client.post("/api/calls/simulate", json={"customer_id": "C001", "customer_input": "1"})

    resp = client.post(
        "/api/details/collect",
        json={
            "customer_id": "C001",
            "message": "My washing machine is not draining water near City Mall. Please send technician 10:00-12:00.",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    decision = data["scheduling_decision"]
    assert decision["decision"] == "waiting_list"
    assert decision["technician_id"] is None
    assert len(decision["alternative_slots"]) >= 1
    assert "14:00-16:00" in decision["alternative_slots"]
    assert "full" in data["agent_message"].lower()

    sched = client.get("/api/schedule/technicians").json()
    assert sched["conflicts_detected"] == 0


def test_case_6_burning_smell_urgent_immediate_handoff(client: TestClient) -> None:
    """CASE 6: Customer reports burning smell -> mark urgent, advise power-off without diagnosing, immediate handoff."""
    client.post("/api/calls/start", json={"customer_id": "C003"})
    client.post("/api/calls/simulate", json={"customer_id": "C003", "customer_input": "1"})

    resp = client.post(
        "/api/details/collect",
        json={
            "customer_id": "C003",
            "message": "There is a strong burning smell and smoke coming from my refrigerator!",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["urgency"] == "urgent"
    assert data["call_status"] == "human_handoff"
    assert data["extracted_details"]["requires_human"] is True
    assert "switch off" in data["agent_message"].lower()
    assert "unplug" in data["agent_message"].lower()
    assert data["human_handoff"] is not None
    assert data["human_handoff"]["reason_category"] == "urgent_safety"

    handoffs = client.get("/api/handoffs").json()["handoffs"]
    c003_handoffs = [h for h in handoffs if h["customer_id"] == "C003"]
    assert len(c003_handoffs) >= 1
    assert c003_handoffs[0]["urgency"] == "urgent"


def test_case_7_unknown_repair_cost_rag_escalates_without_hallucinating(client: TestClient) -> None:
    """CASE 7: Customer asks 'How much will the repair cost?' -> exact non-hallucination message + human handoff."""
    rag_resp = client.post(
        "/api/rag/query",
        json={"question": "How much will the repair cost?", "customer_id": "C002"},
    )
    assert rag_resp.status_code == 200
    data = rag_resp.json()
    assert (
        data["answer"]
        == "I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."
    )
    assert data["found_in_kb"] is False
    assert data["escalated_to_human"] is True
    assert data["human_handoff"] is not None
    assert data["human_handoff"]["reason_category"] == "unknown_faq_pricing"

    # Also verify mid-detail-collection cost question routes through LangGraph RAG -> human handoff
    client.post("/api/calls/start", json={"customer_id": "C001"})
    client.post("/api/calls/simulate", json={"customer_id": "C001", "customer_input": "1"})
    in_call = client.post(
        "/api/details/collect",
        json={"customer_id": "C001", "message": "How much will the repair cost?"},
    )
    assert in_call.status_code == 200
    in_data = in_call.json()
    assert in_data["call_status"] == "human_handoff"
    assert (
        in_data["agent_message"]
        == "I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."
    )


def test_case_8_do_not_call_opt_out_blocks_future_calls(client: TestClient) -> None:
    """CASE 8: Customer says 'Do not call me again.' -> save DND opt-out and block future calls."""
    client.post("/api/calls/start", json={"customer_id": "C004"})
    dnd_resp = client.post(
        "/api/calls/simulate",
        json={"customer_id": "C004", "customer_input": "Do not call me again."},
    )
    assert dnd_resp.status_code == 200
    data = dnd_resp.json()
    assert data["call_status"] == "do_not_call"
    assert data["scheduling_decision"]["decision"] == "do_not_call"

    # Verify customer record updated
    customers = client.get("/api/customers").json()
    c004 = next(c for c in customers if c["customer_id"] == "C004")
    assert c004["dnd_opt_out"] is True

    # Verify future outbound calls are blocked
    blocked_call = client.post("/api/calls/start", json={"customer_id": "C004"})
    assert blocked_call.status_code == 200
    assert blocked_call.json()["call_status"] == "do_not_call"
    assert "blocked" in blocked_call.json()["agent_message"].lower()
