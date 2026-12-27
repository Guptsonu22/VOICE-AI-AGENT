from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.calling_agent import calling_agent_node
from app.agents.decision_agent import build_decision_agent_node
from app.agents.detail_agent import detail_agent_node
from app.agents.faq_rag_agent import faq_rag_agent_node
from app.agents.handoff_agent import build_human_handoff_node
from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository
from app.models.state import AgentState


def _route_from_calling(state: AgentState) -> str:
    nxt = state.get("next_node", "save_results")
    if nxt in {"detail_agent", "faq_rag_agent", "decision_agent", "save_results"}:
        return nxt
    return "save_results"


def _route_from_detail(state: AgentState) -> str:
    nxt = state.get("next_node", "save_results")
    if nxt in {"decision_agent", "faq_rag_agent", "human_handoff", "save_results"}:
        return nxt
    return "save_results"


def _route_from_rag(state: AgentState) -> str:
    nxt = state.get("next_node", "save_results")
    if nxt in {"human_handoff", "save_results"}:
        return nxt
    return "save_results"


def _route_from_decision(state: AgentState) -> str:
    nxt = state.get("next_node", "save_results")
    if nxt in {"human_handoff", "save_results"}:
        return nxt
    return "save_results"


def build_save_results_node(pg_repo: PostgresRepository, mongo_repo: MongoRepository):
    """Factory creating the persistence node updating PostgreSQL and MongoDB."""

    async def save_results_node(state: AgentState) -> dict[str, Any]:
        customer_id = state["customer_id"]
        appointment_id = state["appointment_id"]
        call_status = state.get("call_status", "scheduled")
        raw_input = state.get("customer_response", "")
        reply = state.get("agent_reply", "")
        language = state.get("language", "English")
        trace_id = state.get("trace_id", "")
        history = list(state.get("conversation_history") or [])
        logs = list(state.get("node_logs") or [])
        customer_profile = state.get("customer_profile") or {}
        extracted = state.get("extracted_details")
        decision = state.get("scheduling_decision")
        handoff = state.get("human_handoff")
        resp_type = state.get("persist_response_type") or "detail_update"

        try:
            # Handle DND opt-out persistence + audit ticket
            if call_status == "do_not_call":
                already_dnd = bool(customer_profile.get("dnd_opt_out"))
                pg_repo.set_customer_dnd(customer_id, True)
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status="do_not_call",
                    clear_assignment=True,
                    notes="Customer opted out (Do Not Call / DND); future outbound calls blocked.",
                )
                if not already_dnd and not handoff:
                    handoff_row = pg_repo.create_human_handoff(
                        customer_id=customer_id,
                        appointment_id=appointment_id,
                        reason_category="dnd_request",
                        urgency="normal",
                        decision_reason="Customer requested Do Not Call; automated calls disabled and logged for compliance review.",
                        trace_id=trace_id,
                    )
                    handoff = {
                        **handoff_row,
                        "created_at": handoff_row["created_at"].isoformat()
                        if hasattr(handoff_row.get("created_at"), "isoformat")
                        else str(handoff_row.get("created_at")),
                        "updated_at": handoff_row["updated_at"].isoformat()
                        if hasattr(handoff_row.get("updated_at"), "isoformat")
                        else str(handoff_row.get("updated_at")),
                    }

            elif call_status == "no_answer":
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status="no_answer",
                    clear_assignment=True,
                    notes="Customer did not answer outbound call; did not proceed to detail collection.",
                )
            elif call_status == "wrong_key":
                # Keep appointment pending retry without overwriting existing confirmation unless pending
                appt = state.get("appointment_record") or {}
                if appt.get("status") == "scheduled":
                    pg_repo.update_appointment_state(
                        appointment_id=appointment_id,
                        status="scheduled",
                        notes=f"Wrong key '{state.get('pressed_key')}' pressed; awaiting valid retry (1/2/3).",
                    )
            elif call_status == "confirmed" and state.get("action_type") == "call_turn" and not decision:
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status="confirmed",
                    notes="Customer pressed 1 to confirm; collecting repair details and time slot.",
                )
            elif call_status == "rescheduled" and state.get("action_type") == "call_turn" and not decision:
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status="rescheduled",
                    notes="Customer pressed 3 to reschedule; awaiting new preferred slot.",
                )
            elif call_status == "needs_clarification":
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status="needs_clarification",
                    notes="Ambiguous or incomplete details require customer clarification.",
                )

            if reply:
                pg_repo.record_call_response(
                    customer_id=customer_id,
                    appointment_id=appointment_id,
                    pressed_key=state.get("pressed_key"),
                    raw_input=raw_input or None,
                    response_type=resp_type if resp_type in {
                        "confirmed",
                        "cancelled",
                        "rescheduled",
                        "wrong_key",
                        "no_answer",
                        "do_not_call",
                        "faq_query",
                        "detail_update",
                        "clarification",
                    } else "detail_update",
                    call_status=call_status,
                    agent_message=reply,
                    language=language,
                    trace_id=trace_id,
                )

            # Persist documents to MongoDB
            await mongo_repo.save_transcript(
                customer_id=customer_id,
                appointment_id=appointment_id,
                call_status=call_status,
                language=language,
                messages=history,
            )

            if extracted:
                await mongo_repo.save_extracted_details(
                    appointment_id=appointment_id,
                    details=extracted,
                    raw_utterance=raw_input,
                    trace_id=trace_id,
                )

            if handoff:
                await mongo_repo.save_handoff_case(
                    {
                        "handoff_id": handoff["handoff_id"],
                        "customer_id": customer_id,
                        "appointment_id": appointment_id,
                        "customer_name": customer_profile.get("name", ""),
                        "appliance_type": (extracted or {}).get("appliance_type")
                        or (state.get("appointment_record") or {}).get("appliance_type", ""),
                        "reason_category": handoff.get("reason_category", "unclear_details"),
                        "urgency": handoff.get("urgency", "normal"),
                        "decision_reason": handoff.get("decision_reason", ""),
                        "review_status": handoff.get("review_status", "pending"),
                        "conversation_snapshot": history[-6:],
                        "trace_id": trace_id,
                    }
                )

            logs.append({"node": "save_results", "status": "persisted", "timestamp": datetime.now(UTC).isoformat()})

            status_flag = "escalated" if handoff or call_status == "human_handoff" else (
                "warning" if call_status in {"wrong_key", "no_answer", "needs_clarification"} else "success"
            )
            await mongo_repo.save_decision_log(
                {
                    "trace_id": trace_id,
                    "customer_id": customer_id,
                    "appointment_id": appointment_id,
                    "call_status": call_status,
                    "decision": (decision or {}).get("decision", call_status),
                    "technician_id": (decision or {}).get("technician_id"),
                    "time_slot": (decision or {}).get("time_slot"),
                    "reason": (decision or {}).get("reason") or reply,
                    "nodes_executed": [entry.get("node") for entry in logs if entry.get("node")],
                    "status": status_flag,
                    "error_message": state.get("error_message"),
                }
            )

            return {
                "human_handoff": handoff,
                "node_logs": logs,
            }
        except Exception as exc:
            logs.append({"node": "save_results", "status": "error", "error": str(exc)})
            return {
                "error_message": f"Persistence failed: {exc}",
                "node_logs": logs,
            }

    return save_results_node


def build_voice_agent_graph(pg_repo: PostgresRepository, mongo_repo: MongoRepository):
    """Compile the 6-node LangGraph StateGraph with conditional routing and checkpointing."""
    workflow = StateGraph(AgentState)

    workflow.add_node("calling_agent", calling_agent_node)
    workflow.add_node("detail_agent", detail_agent_node)
    workflow.add_node("faq_rag_agent", faq_rag_agent_node)
    workflow.add_node("decision_agent", build_decision_agent_node(pg_repo))
    workflow.add_node("human_handoff", build_human_handoff_node(pg_repo))
    workflow.add_node("save_results", build_save_results_node(pg_repo, mongo_repo))

    workflow.add_edge(START, "calling_agent")

    workflow.add_conditional_edges(
        "calling_agent",
        _route_from_calling,
        {
            "detail_agent": "detail_agent",
            "faq_rag_agent": "faq_rag_agent",
            "decision_agent": "decision_agent",
            "save_results": "save_results",
        },
    )

    workflow.add_conditional_edges(
        "detail_agent",
        _route_from_detail,
        {
            "decision_agent": "decision_agent",
            "faq_rag_agent": "faq_rag_agent",
            "human_handoff": "human_handoff",
            "save_results": "save_results",
        },
    )

    workflow.add_conditional_edges(
        "faq_rag_agent",
        _route_from_rag,
        {
            "human_handoff": "human_handoff",
            "save_results": "save_results",
        },
    )

    workflow.add_conditional_edges(
        "decision_agent",
        _route_from_decision,
        {
            "human_handoff": "human_handoff",
            "save_results": "save_results",
        },
    )

    workflow.add_edge("human_handoff", "save_results")
    workflow.add_edge("save_results", END)

    checkpointer = MemorySaver()
    return workflow.compile(checkpointer=checkpointer)
