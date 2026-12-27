from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.database.postgres import PostgresRepository
from app.models.state import AgentState


def build_human_handoff_node(pg_repo: PostgresRepository):
    """Factory creating the Human Handoff escalation node backed by PostgreSQL."""

    def human_handoff_node(state: AgentState) -> dict[str, Any]:
        customer_id = state["customer_id"]
        appointment_id = state["appointment_id"]
        extracted = state.get("extracted_details") or {}
        urgency = extracted.get("urgency") or state.get("urgency") or "normal"
        category = state.get("handoff_category") or "unclear_details"
        reason = state.get("handoff_reason") or "Case requires human coordinator follow-up."
        trace_id = state.get("trace_id")
        history = list(state.get("conversation_history") or [])
        logs = list(state.get("node_logs") or [])

        # Release any existing booked slot if escalated for safety/unclear conflict
        if category == "urgent_safety":
            pg_repo.update_appointment_state(
                appointment_id=appointment_id,
                status="human_handoff",
                urgency="urgent",
                clear_assignment=True,
                notes=reason,
            )

        handoff_row = pg_repo.create_human_handoff(
            customer_id=customer_id,
            appointment_id=appointment_id,
            reason_category=category,
            urgency=urgency,
            decision_reason=reason,
            trace_id=trace_id,
        )

        # Keep needs_clarification status distinct when Case 4 invites follow-up, else human_handoff
        call_status = "needs_clarification" if category == "unclear_details" and state.get("call_status") == "needs_clarification" else "human_handoff"
        if call_status == "needs_clarification":
            pg_repo.update_appointment_state(
                appointment_id=appointment_id,
                status="needs_clarification",
                notes=reason,
            )

        decision = {
            "customer_id": customer_id,
            "decision": "human_handoff",
            "technician_id": None,
            "time_slot": None,
            "reason": reason,
            "alternative_slots": [],
            "waitlist_promotions": [],
        }
        logs.append(
            {
                "node": "human_handoff",
                "handoff_id": handoff_row["handoff_id"],
                "category": category,
                "urgency": urgency,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )

        return {
            "call_status": call_status,
            "human_handoff": {
                **handoff_row,
                "created_at": handoff_row["created_at"].isoformat()
                if hasattr(handoff_row.get("created_at"), "isoformat")
                else str(handoff_row.get("created_at")),
                "updated_at": handoff_row["updated_at"].isoformat()
                if hasattr(handoff_row.get("updated_at"), "isoformat")
                else str(handoff_row.get("updated_at")),
            },
            "scheduling_decision": decision,
            "next_node": "save_results",
            "conversation_history": history,
            "node_logs": logs,
        }

    return human_handoff_node
