from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.database.postgres import PostgresRepository
from app.models.state import AgentState
from app.schemas.agent import SchedulingDecision
from app.services.llm_service import canonicalize_time_slot


def _append_message(
    history: list[dict[str, Any]], role: str, content: str, node: str = "decision_agent"
) -> list[dict[str, Any]]:
    updated = list(history or [])
    updated.append(
        {
            "role": role,
            "node": node,
            "content": content,
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )
    return updated


def build_decision_agent_node(pg_repo: PostgresRepository):
    """Factory creating the Decision Agent node bound to the transactional PostgreSQL repository."""

    def decision_agent_node(state: AgentState) -> dict[str, Any]:
        customer_id = state["customer_id"]
        appointment_id = state["appointment_id"]
        appointment = state.get("appointment_record") or {}
        extracted = state.get("extracted_details") or {}
        history = list(state.get("conversation_history") or [])
        logs = list(state.get("node_logs") or [])
        intent = state.get("intent", "")
        urgency = extracted.get("urgency") or state.get("urgency") or appointment.get("urgency", "normal")

        # Safety / urgent check
        if urgency == "urgent" or extracted.get("requires_human"):
            logs.append({"node": "decision_agent", "status": "routed_to_handoff"})
            return {
                "next_node": "human_handoff",
                "handoff_category": state.get("handoff_category") or "urgent_safety",
                "handoff_reason": state.get("handoff_reason") or "Urgent or unclear case requires human review.",
                "node_logs": logs,
            }

        # Case 3: Post-confirm change ("Actually, I will not be home")
        if intent == "post_confirm_change":
            pg_repo.update_appointment_state(
                appointment_id=appointment_id,
                status="rescheduled",
                clear_assignment=True,
                notes="Customer confirmed earlier then reported unavailability ('not home'); slot released pending new slot.",
            )
            decision = {
                "customer_id": customer_id,
                "decision": "rescheduled",
                "technician_id": None,
                "time_slot": None,
                "reason": "Customer indicated unavailability after confirming; appointment moved from confirmed to reschedule pending new slot.",
                "alternative_slots": ["09:00-11:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"],
                "waitlist_promotions": [],
            }
            logs.append({"node": "decision_agent", "decision": "rescheduled"})
            return {
                "call_status": "rescheduled",
                "scheduling_decision": decision,
                "next_node": "save_results",
                "conversation_history": history,
                "node_logs": logs,
            }

        # Case: Cancellation (Press 2) -> Release slot and backfill from waiting list
        if state.get("call_status") == "cancelled" or intent == "cancel":
            cancel_res = pg_repo.cancel_and_promote_waitlist_tx(
                appointment_id=appointment_id,
                reason="Customer cancelled tomorrow's repair visit via outbound confirmation.",
            )
            promotions = cancel_res.get("waitlist_promotions", [])
            if promotions:
                promo = promotions[0]
                reply = (
                    f"Your appointment {appointment_id} has been cancelled with no charge. "
                    f"The freed {promo['time_slot']} slot ({promo['technician_id']}) was automatically allocated to "
                    f"waiting-list customer {promo['customer_id']} ({promo['customer_name']})."
                )
                reason = (
                    f"Visit cancelled by customer; freed {promo['technician_id']} {promo['time_slot']} slot "
                    f"promoted to waiting-list customer {promo['customer_id']}."
                )
            else:
                reply = f"Your appointment {appointment_id} has been cancelled with no cancellation fee."
                reason = "Appointment cancelled by customer and any reserved technician slot was released."

            history = _append_message(history, "agent", reply, "decision_agent")
            decision = {
                "customer_id": customer_id,
                "decision": "cancelled",
                "technician_id": None,
                "time_slot": None,
                "reason": reason,
                "alternative_slots": [],
                "waitlist_promotions": promotions,
            }
            logs.append({"node": "decision_agent", "decision": "cancelled", "promotions": len(promotions)})
            return {
                "call_status": "cancelled",
                "agent_reply": reply,
                "scheduling_decision": decision,
                "next_node": "save_results",
                "conversation_history": history,
                "node_logs": logs,
            }

        # Confirmation or Reschedule with complete details -> Check conflicts & book technician
        appliance_type = extracted.get("appliance_type") or appointment.get("appliance_type", "")
        problem_desc = extracted.get("problem_description") or appointment.get("problem_description", "")
        landmark = extracted.get("address_landmark")
        if landmark:
            pg_repo.update_customer_landmark(customer_id, landmark)

        requested_raw = (
            state.get("requested_slot")
            or extracted.get("preferred_time_slot")
            or appointment.get("preferred_time_slot")
            or "14:00-16:00"
        )
        requested_slot = canonicalize_time_slot(requested_raw) or "14:00-16:00"

        # Update problem/appliance first before slot booking
        target_decision = "rescheduled" if intent == "reschedule" or state.get("call_status") == "rescheduled" else "assigned"

        # Pre-check availability across specialists
        available_techs, alt_slots = pg_repo.check_available_technicians(
            appliance_type=appliance_type,
            requested_slot=requested_slot,
            exclude_appointment_id=appointment_id,
        )

        if available_techs:
            booking = pg_repo.book_technician_slot_tx(
                appointment_id=appointment_id,
                customer_id=customer_id,
                appliance_type=appliance_type,
                requested_slot=requested_slot,
                decision_status=target_decision,
                preferred_technician_id=available_techs[0]["technician_id"],
            )
            if booking.get("booked"):
                pg_repo.update_appointment_state(
                    appointment_id=appointment_id,
                    status=target_decision,
                    appliance_type=appliance_type,
                    problem_description=problem_desc,
                    preferred_time_slot=requested_slot,
                    confirmed_time_slot=requested_slot,
                    assigned_technician_id=booking["technician_id"],
                    notes=booking["reason"],
                )
                reply = (
                    f"All set! Your {appliance_type} repair is {target_decision} for tomorrow {requested_slot} "
                    f"with technician {booking['technician_id']} ({booking['technician_name']})."
                )
                history = _append_message(history, "agent", reply, "decision_agent")
                decision = SchedulingDecision(
                    customer_id=customer_id,
                    decision=target_decision,
                    technician_id=booking["technician_id"],
                    time_slot=requested_slot,
                    reason=booking["reason"],
                    alternative_slots=[],
                    waitlist_promotions=[],
                ).model_dump()
                logs.append({"node": "decision_agent", "decision": target_decision, "tech": booking["technician_id"]})
                return {
                    "call_status": target_decision,
                    "agent_reply": reply,
                    "scheduling_decision": decision,
                    "next_node": "save_results",
                    "conversation_history": history,
                    "node_logs": logs,
                }

        # Case 5: Requested slot is already full across all 3 technicians -> Offer alternatives or waiting list
        wl_row = pg_repo.enroll_waiting_list_tx(
            customer_id=customer_id,
            appointment_id=appointment_id,
            appliance_type=appliance_type,
            problem_description=problem_desc,
            preferred_time_slot=requested_slot,
        )
        alt_text = ", ".join(alt_slots[:3]) if alt_slots else "no other slots today"
        reply = (
            f"The {requested_slot} window is currently full across all 3 technicians. "
            f"Available alternative slots tomorrow are: {alt_text}. "
            f"In the meantime, I have placed you on our priority waiting list ({wl_row['waiting_id']}) for {requested_slot}."
        )
        history = _append_message(history, "agent", reply, "decision_agent")
        decision = {
            "customer_id": customer_id,
            "decision": "waiting_list",
            "technician_id": None,
            "time_slot": requested_slot,
            "reason": f"Requested slot {requested_slot} is full; offered alternative slots ({alt_text}) and added to waiting list {wl_row['waiting_id']}.",
            "alternative_slots": alt_slots,
            "waitlist_promotions": [],
        }
        logs.append({"node": "decision_agent", "decision": "waiting_list", "slot_full": requested_slot})
        return {
            "call_status": "waiting_list",
            "agent_reply": reply,
            "scheduling_decision": decision,
            "next_node": "save_results",
            "conversation_history": history,
            "node_logs": logs,
        }

    return decision_agent_node
