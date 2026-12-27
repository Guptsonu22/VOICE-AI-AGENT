from __future__ import annotations

import uuid

from app.agents.calling_agent import EXACT_GREETING, calling_agent_node
from app.agents.decision_agent import build_decision_agent_node
from app.agents.detail_agent import detail_agent_node
from app.agents.faq_rag_agent import faq_rag_agent_node
from app.agents.handoff_agent import build_human_handoff_node
from app.config.settings import get_settings
from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository
from app.database.seed import reset_all_demo_data
from app.graph.workflow import (
    _route_from_calling,
    _route_from_decision,
    _route_from_detail,
    _route_from_rag,
    build_save_results_node,
    build_voice_agent_graph,
)
from app.models.state import AgentState
from app.rag.knowledge_base import EXACT_MISSING_PRICE_RESPONSE
from app.schemas.agent import ExtractedRepairDetails, SchedulingDecision


def _base_state(customer_id: str = "C001", appointment_id: str = "A001", **overrides) -> AgentState:
    state: AgentState = {
        "customer_id": customer_id,
        "appointment_id": appointment_id,
        "call_status": "scheduled",
        "customer_response": "",
        "conversation_history": [],
        "extracted_details": None,
        "faq_answer": None,
        "urgency": "normal",
        "scheduling_decision": None,
        "human_handoff": None,
        "error_message": None,
        "action_type": "call_turn",
        "intent": "confirm",
        "simulate_no_answer": False,
        "language": "English",
        "needs_clarification": False,
        "trace_id": str(uuid.uuid4()),
        "node_logs": [],
        "customer_profile": {
            "customer_id": customer_id,
            "name": "Priya Sharma",
            "phone": "+91-98201-00001",
            "address": "Flat 402, Lotus Residency",
            "address_landmark": "Near City Mall",
            "preferred_language": "English",
            "dnd_opt_out": False,
        },
        "appointment_record": {
            "appointment_id": appointment_id,
            "customer_id": customer_id,
            "appliance_type": "Washing Machine",
            "problem_description": "Machine is not draining water",
            "preferred_time_slot": "14:00-16:00",
            "status": "scheduled",
            "urgency": "normal",
        },
    }
    state.update(overrides)
    return state


def test_langgraph_topology_nodes_and_conditional_routers() -> None:
    """Verify compiled LangGraph contains all 6 nodes and all conditional routers work accurately."""
    settings = get_settings()
    pg_repo = PostgresRepository(settings=settings)
    mongo_repo = MongoRepository(settings=settings)
    try:
        graph = build_voice_agent_graph(pg_repo, mongo_repo)
        drawable = graph.get_graph()
        expected_nodes = {
            "calling_agent",
            "detail_agent",
            "faq_rag_agent",
            "decision_agent",
            "human_handoff",
            "save_results",
        }
        assert expected_nodes.issubset(set(drawable.nodes.keys()))
    finally:
        pg_repo.close()
        mongo_repo.close()

    # Conditional edge helper checks
    assert _route_from_calling({"next_node": "detail_agent"}) == "detail_agent"
    assert _route_from_calling({"next_node": "decision_agent"}) == "decision_agent"
    assert _route_from_calling({"next_node": "faq_rag_agent"}) == "faq_rag_agent"
    assert _route_from_calling({"next_node": "unknown"}) == "save_results"

    assert _route_from_detail({"next_node": "decision_agent"}) == "decision_agent"
    assert _route_from_detail({"next_node": "faq_rag_agent"}) == "faq_rag_agent"
    assert _route_from_detail({"next_node": "human_handoff"}) == "human_handoff"
    assert _route_from_detail({"next_node": "unexpected"}) == "save_results"

    assert _route_from_rag({"next_node": "human_handoff"}) == "human_handoff"
    assert _route_from_rag({"next_node": "other"}) == "save_results"

    assert _route_from_decision({"next_node": "human_handoff"}) == "human_handoff"
    assert _route_from_decision({"next_node": "other"}) == "save_results"


def test_node_calling_agent_all_branches() -> None:
    """Directly test calling_agent_node for keys 1, 2, 3, wrong key 7, no_answer, DND, and FAQ."""
    r1 = calling_agent_node(_base_state(customer_response="1"))
    assert r1["call_status"] == "confirmed"
    assert r1["next_node"] == "detail_agent"
    assert r1["conversation_history"][0]["content"] == EXACT_GREETING

    r2 = calling_agent_node(_base_state(customer_response="2"))
    assert r2["call_status"] == "cancelled"
    assert r2["next_node"] == "decision_agent"

    r3 = calling_agent_node(_base_state(customer_response="3"))
    assert r3["call_status"] == "rescheduled"
    assert r3["next_node"] == "detail_agent"

    r7 = calling_agent_node(_base_state(customer_response="7"))
    assert r7["call_status"] == "wrong_key"
    assert r7["next_node"] == "save_results"

    rna = calling_agent_node(_base_state(simulate_no_answer=True))
    assert rna["call_status"] == "no_answer"
    assert rna["next_node"] == "save_results"

    rdnd = calling_agent_node(_base_state(customer_response="Do not call me again."))
    assert rdnd["call_status"] == "do_not_call"
    assert rdnd["scheduling_decision"]["decision"] == "do_not_call"
    assert rdnd["next_node"] == "save_results"

    r_blocked = calling_agent_node(
        _base_state(customer_profile={"customer_id": "C001", "dnd_opt_out": True})
    )
    assert r_blocked["call_status"] == "do_not_call"
    assert "blocked" in r_blocked["agent_reply"].lower()

    r_faq = calling_agent_node(_base_state(customer_response="How much will the repair cost?"))
    assert r_faq["next_node"] == "faq_rag_agent"


def test_node_detail_agent_multilingual_safety_and_ambiguity() -> None:
    """Directly test detail_agent_node across English, Hindi, Hinglish, safety, ambiguity, and Case 3."""
    # Complete English extraction -> decision_agent
    res_en = detail_agent_node(
        _base_state(
            action_type="detail_turn",
            customer_response="My washing machine is not draining water near City Mall at 14:00-16:00.",
        )
    )
    assert res_en["next_node"] == "decision_agent"
    parsed_en = ExtractedRepairDetails.model_validate(res_en["extracted_details"])
    assert parsed_en.language == "English"
    assert parsed_en.missing_fields == []
    assert parsed_en.preferred_time_slot == "14:00-16:00"

    # Hindi extraction -> decision_agent
    res_hi = detail_agent_node(
        _base_state(
            customer_id="C003",
            action_type="detail_turn",
            customer_response="मेरी फ्रिज नीचे से ठंडी नहीं हो रही है। हनुमान मंदिर चौक के पास घर है। सुबह 9 से 11 बजे भेज दीजिए।",
        )
    )
    assert res_hi["next_node"] == "decision_agent"
    parsed_hi = ExtractedRepairDetails.model_validate(res_hi["extracted_details"])
    assert parsed_hi.language == "Hindi"
    assert parsed_hi.appliance_type == "Refrigerator"
    assert parsed_hi.preferred_time_slot == "09:00-11:00"

    # Incomplete Hinglish -> save_results asking follow-up
    res_hl = detail_agent_node(
        _base_state(
            customer_id="C002",
            action_type="detail_turn",
            customer_response="Mera split AC thandi hawa nahi de raha hai, Sector 18 Metro ke paas.",
        )
    )
    assert res_hl["next_node"] == "save_results"
    assert res_hl["needs_clarification"] is True
    assert "preferred_time_slot" in res_hl["extracted_details"]["missing_fields"]

    # Ambiguous time -> human_handoff
    res_amb = detail_agent_node(
        _base_state(
            action_type="detail_turn",
            customer_response="Come sometime after lunch, maybe. Washing machine issue near City Mall.",
        )
    )
    assert res_amb["next_node"] == "human_handoff"
    assert res_amb["call_status"] == "needs_clarification"
    assert res_amb["extracted_details"]["preferred_time_slot"] == ""

    # Safety-critical -> immediate urgent human_handoff
    res_safe = detail_agent_node(
        _base_state(
            action_type="detail_turn",
            customer_response="There is a burning smell and sparks coming out!",
        )
    )
    assert res_safe["next_node"] == "human_handoff"
    assert res_safe["urgency"] == "urgent"
    assert res_safe["extracted_details"]["requires_human"] is True
    assert "unplug" in res_safe["agent_reply"].lower()

    # Post-confirm unavailability -> decision_agent
    res_case3 = detail_agent_node(
        _base_state(
            action_type="detail_turn",
            customer_response="Actually, I will not be home.",
        )
    )
    assert res_case3["next_node"] == "decision_agent"
    assert res_case3["intent"] == "post_confirm_change"

    # Mid-call pricing question -> faq_rag_agent
    res_faq = detail_agent_node(
        _base_state(
            action_type="detail_turn",
            customer_response="How much will the repair cost?",
        )
    )
    assert res_faq["next_node"] == "faq_rag_agent"


def test_node_faq_rag_agent() -> None:
    """Directly test faq_rag_agent_node for grounded KB hits vs missing pricing escalation."""
    known = faq_rag_agent_node(
        _base_state(
            action_type="rag_turn",
            customer_response="What is the standard inspection visit fee?",
        )
    )
    assert known["next_node"] == "save_results"
    assert known["faq_answer"]["found_in_kb"] is True
    assert "299" in known["agent_reply"]

    unknown = faq_rag_agent_node(
        _base_state(
            action_type="rag_turn",
            customer_response="How much will the repair cost?",
        )
    )
    assert unknown["next_node"] == "human_handoff"
    assert unknown["agent_reply"] == EXACT_MISSING_PRICE_RESPONSE
    assert unknown["faq_answer"]["escalated_to_human"] is True


async def test_nodes_decision_handoff_and_save_results() -> None:
    """Directly test decision_agent, human_handoff, and save_results nodes against PostgreSQL & MongoDB."""
    settings = get_settings()
    pg_repo = PostgresRepository(settings=settings)
    mongo_repo = MongoRepository(settings=settings)
    try:
        await reset_all_demo_data(pg_repo, mongo_repo)
        decision_node = build_decision_agent_node(pg_repo)
        handoff_node = build_human_handoff_node(pg_repo)
        save_node = build_save_results_node(pg_repo, mongo_repo)

        # 1. Decision Agent: Assign open slot 14:00-16:00 for C001
        dec_ok = decision_node(
            _base_state(
                customer_id="C001",
                appointment_id="A001",
                requested_slot="14:00-16:00",
                extracted_details={
                    "customer_id": "C001",
                    "appliance_type": "Washing Machine",
                    "problem_description": "Not draining water",
                    "address_landmark": "Near City Mall",
                    "preferred_time_slot": "14:00-16:00",
                    "language": "English",
                    "urgency": "normal",
                    "requires_human": False,
                    "missing_fields": [],
                    "extraction_confidence": 0.96,
                },
            )
        )
        assert dec_ok["next_node"] == "save_results"
        parsed_dec = SchedulingDecision.model_validate(dec_ok["scheduling_decision"])
        assert parsed_dec.decision == "assigned"
        assert parsed_dec.technician_id in {"T001", "T002", "T003"}

        # 2. Decision Agent: Full slot 10:00-12:00 for C002 -> waiting_list + alternatives
        dec_full = decision_node(
            _base_state(
                customer_id="C002",
                appointment_id="A002",
                requested_slot="10:00-12:00",
                extracted_details={
                    "customer_id": "C002",
                    "appliance_type": "Air Conditioner",
                    "problem_description": "Not cooling",
                    "address_landmark": "Sector 18",
                    "preferred_time_slot": "10:00-12:00",
                    "language": "English",
                    "urgency": "normal",
                    "requires_human": False,
                    "missing_fields": [],
                    "extraction_confidence": 0.95,
                },
            )
        )
        assert dec_full["scheduling_decision"]["decision"] == "waiting_list"
        assert len(dec_full["scheduling_decision"]["alternative_slots"]) >= 1

        # 3. Human Handoff Agent + Save Results persistence
        hh_state = _base_state(
            customer_id="C003",
            appointment_id="A003",
            urgency="urgent",
            handoff_category="urgent_safety",
            handoff_reason="Direct node unit test burning smell escalation.",
            agent_reply="Please switch off and unplug the appliance if safe.",
        )
        hh_out = handoff_node(hh_state)
        assert hh_out["next_node"] == "save_results"
        assert hh_out["human_handoff"]["reason_category"] == "urgent_safety"

        merged_state: AgentState = {**hh_state, **hh_out}
        save_out = await save_node(merged_state)
        assert save_out["node_logs"][-1]["node"] == "save_results"
        assert save_out["node_logs"][-1]["status"] == "persisted"

        # Verify MongoDB persistence
        handoff_cases = await mongo_repo.list_handoff_cases(limit=10)
        assert any(c["customer_id"] == "C003" for c in handoff_cases)
    finally:
        pg_repo.close()
        mongo_repo.close()
