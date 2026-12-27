from __future__ import annotations

import json
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.config.settings import get_settings
from app.database.postgres import PostgresRepository, tomorrow_date
from app.models.db_models import (
    Appointment,
    Customer,
    Technician,
    TechnicianSchedule,
    WaitingListEntry,
)
from app.schemas.agent import ExtractedRepairDetails


def test_overview_initial_seed_counts(client: TestClient) -> None:
    """Verify deterministic initial state: 10 appointments, 3 technicians, 4 waiting list."""
    health = client.get("/api/health").json()
    assert health["databases"]["postgresql"]["status"] == "healthy"
    assert health["databases"]["mongodb"]["status"] == "healthy"

    ov = client.get("/api/dashboard/overview").json()
    assert ov["total_appointments"] == 10
    assert ov["total_technicians"] == 3
    assert ov["waiting_list_customers"] == 4
    assert ov["confirmed_appointments"] == 3
    assert ov["cancelled_appointments"] == 1
    assert ov["no_answer_cases"] == 1


def test_cancellation_frees_slot_and_promotes_waiting_list(client: TestClient) -> None:
    """Cancelling A005 (T001 10:00-12:00) releases slot and immediately promotes W001 (C011)."""
    resp = client.post(
        "/api/calls/simulate",
        json={"customer_id": "C005", "appointment_id": "A005", "customer_input": "2"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["call_status"] == "cancelled"
    assert data["scheduling_decision"]["decision"] == "cancelled"
    promotions = data["scheduling_decision"]["waitlist_promotions"]
    assert len(promotions) == 1
    assert promotions[0]["customer_id"] == "C011"
    assert promotions[0]["technician_id"] == "T001"
    assert promotions[0]["time_slot"] == "10:00-12:00"

    wl = client.get("/api/waiting-list").json()
    w001 = next(w for w in wl if w["waiting_id"] == "W001")
    assert w001["status"] == "promoted"
    assert w001["promoted_technician_id"] == "T001"


def test_hindi_and_hinglish_multilingual_extraction_and_assignment(client: TestClient) -> None:
    """Verify Hindi (Devanagari) and Hinglish detail collection produces valid JSON and schedules technicians."""
    # Hindi test on C003
    client.post("/api/calls/start", json={"customer_id": "C003"})
    client.post("/api/calls/simulate", json={"customer_id": "C003", "customer_input": "1"})
    hi_resp = client.post(
        "/api/details/collect",
        json={
            "customer_id": "C003",
            "message": "मेरी फ्रिज नीचे से ठंडी नहीं हो रही है। हनुमान मंदिर चौक के पास घर है। सुबह 9 से 11 बजे भेज दीजिए।",
        },
    )
    assert hi_resp.status_code == 200
    hi_data = hi_resp.json()
    assert hi_data["extracted_details"]["language"] == "Hindi"
    assert hi_data["extracted_details"]["appliance_type"] == "Refrigerator"
    assert hi_data["extracted_details"]["missing_fields"] == []
    assert hi_data["scheduling_decision"]["decision"] == "assigned"
    assert hi_data["scheduling_decision"]["time_slot"] == "09:00-11:00"

    # Hinglish test on C002
    client.post("/api/calls/start", json={"customer_id": "C002"})
    client.post("/api/calls/simulate", json={"customer_id": "C002", "customer_input": "3"})
    hl_resp = client.post(
        "/api/details/collect",
        json={
            "customer_id": "C002",
            "message": "Mera split AC thandi hawa nahi de raha hai, Sector 18 Metro Gate 2 ke paas, 12 se 2 baje bhej dena.",
        },
    )
    assert hl_resp.status_code == 200
    hl_data = hl_resp.json()
    assert hl_data["extracted_details"]["language"] == "Hinglish"
    assert hl_data["extracted_details"]["appliance_type"] == "Air Conditioner"
    assert hl_data["scheduling_decision"]["decision"] == "rescheduled"
    assert hl_data["scheduling_decision"]["time_slot"] == "12:00-14:00"


def test_rag_grounded_faq_and_inspection_fee(client: TestClient) -> None:
    """Verify known inspection fee & supported appliances answer directly without escalation."""
    fee_resp = client.post("/api/rag/query", json={"question": "What is the standard inspection visit fee?"})
    assert fee_resp.status_code == 200
    fee_data = fee_resp.json()
    assert fee_data["found_in_kb"] is True
    assert fee_data["escalated_to_human"] is False
    assert "299" in fee_data["answer"]

    tv_resp = client.post("/api/rag/query", json={"question": "Do you repair televisions or laptops?"})
    assert tv_resp.status_code == 200
    tv_data = tv_resp.json()
    assert tv_data["found_in_kb"] is True
    assert "do not" in tv_data["answer"].lower()


def test_postgres_unique_constraint_prevents_double_booking(client: TestClient) -> None:
    """Verify database-level partial unique index blocks duplicate (technician_id, date, time_slot)."""
    settings = get_settings()
    with psycopg.connect(settings.database_url) as conn, pytest.raises(psycopg.errors.UniqueViolation):
        with conn.cursor() as cur:
            # T001 already has A005 booked at 10:00-12:00 tomorrow
            cur.execute(
                """
                    INSERT INTO technician_schedules (
                        technician_id, appointment_id, customer_id,
                        scheduled_date, time_slot, status, assigned_reason
                    ) VALUES ('T001', 'A001', 'C001', %s, '10:00-12:00', 'booked', 'Duplicate test');
                    """,
                (tomorrow_date(),),
            )


def test_training_examples_jsonl_schema_valid() -> None:
    """Verify data/training_examples.jsonl contains 10 valid JSONL records matching ExtractedRepairDetails."""
    settings = get_settings()
    jsonl_path: Path = settings.data_dir / "training_examples.jsonl"
    lines = [ln.strip() for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 10
    languages = set()
    for line in lines:
        row = json.loads(line)
        assistant_msg = next(m["content"] for m in row["messages"] if m["role"] == "assistant")
        parsed = ExtractedRepairDetails.model_validate_json(assistant_msg)
        languages.add(parsed.language)
    assert {"English", "Hindi", "Hinglish"}.issubset(languages)


def test_monitoring_exposes_demo_sql_and_mongodb_queries(client: TestClient) -> None:
    """Verify monitoring endpoint returns live grouped technician SQL result and MongoDB handoffs."""
    mon = client.get("/api/monitoring/logs").json()
    assert "demo_queries" in mon
    dq = mon["demo_queries"]
    assert "GROUP BY" in dq["postgres_schedule_sql"]
    assert len(dq["postgres_schedule_result"]) == 3
    assert "human_handoff_cases" in dq["mongodb_handoffs_query"]
    assert len(dq["mongodb_handoffs_result"]) >= 1


def test_sqlalchemy_orm_models_and_constraints(client: TestClient) -> None:
    """Verify SQLAlchemy ORM models, relationships, seed counts, and IntegrityError on double booking."""
    repo = PostgresRepository()
    try:
        with repo.get_session() as session:
            customers = session.query(Customer).all()
            technicians = session.query(Technician).all()
            appointments = session.query(Appointment).all()
            waitlist = session.query(WaitingListEntry).all()

            assert len(customers) == 14
            assert len(technicians) == 3
            assert len(appointments) == 10
            assert len(waitlist) == 4

            c005 = session.get(Customer, "C005")
            assert c005 is not None
            assert len(c005.appointments) == 1
            assert c005.appointments[0].assigned_technician is not None
            assert c005.appointments[0].assigned_technician.technician_id == "T001"

        with pytest.raises(IntegrityError), repo.get_session() as session:
            session.add(
                TechnicianSchedule(
                    technician_id="T001",
                    appointment_id="A001",
                    customer_id="C001",
                    scheduled_date=tomorrow_date(),
                    time_slot="10:00-12:00",
                    status="booked",
                    assigned_reason="ORM double-booking check",
                )
            )
    finally:
        repo.close()


def test_customer_technician_and_root_health_endpoints(client: TestClient) -> None:
    """Verify root /health, /api/technicians, and /api/customers/{id} endpoints."""
    root_h = client.get("/health")
    assert root_h.status_code == 200
    assert root_h.json()["status"] == "ok"

    techs = client.get("/api/technicians")
    assert techs.status_code == 200
    assert len(techs.json()) == 3

    c001 = client.get("/api/customers/C001")
    assert c001.status_code == 200
    assert c001.json()["name"] == "Priya Sharma"

    missing = client.get("/api/customers/C999")
    assert missing.status_code == 404


def test_appointment_and_api_double_booking_prevention(client: TestClient) -> None:
    """Verify both uq_appointment_active_slot index and API schedule assignment prevent double booking."""
    settings = get_settings()
    # uq_appointment_active_slot: A005 cannot hold two active booked slots simultaneously
    with psycopg.connect(settings.database_url) as conn, pytest.raises(psycopg.errors.UniqueViolation):
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO technician_schedules (
                    technician_id, appointment_id, customer_id,
                    scheduled_date, time_slot, status, assigned_reason
                ) VALUES ('T002', 'A005', 'C005', %s, '14:00-16:00', 'booked', 'Second active slot test');
                """,
                (tomorrow_date(),),
            )

    # API schedule assignment for full slot 10:00-12:00 must reject booking and propose alternatives
    assign_resp = client.post(
        "/api/schedule/assign",
        json={
            "action": "assign",
            "customer_id": "C001",
            "preferred_time_slot": "10:00-12:00",
        },
    )
    assert assign_resp.status_code == 200
    body = assign_resp.json()
    assert body["booked"] is False
    assert "already booked" in body["reason"].lower()
    assert len(body["alternative_slots"]) >= 1

    # Verify zero conflicts in schedule audit
    sched = client.get("/api/schedule/technicians").json()
    assert sched["conflicts_detected"] == 0
