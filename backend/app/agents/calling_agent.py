from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from app.models.state import AgentState
from app.services.llm_service import (
    detect_language,
    is_dnd_request,
    is_faq_question,
    is_not_home_or_cancel_change,
    is_safety_critical,
)

EXACT_GREETING = (
    "Hello! This is the Home Appliance Repair Service. Your repair visit is scheduled for tomorrow. "
    "Press 1 to confirm, 2 to cancel, or 3 to reschedule."
)


def _append_message(
    history: list[dict[str, Any]], role: str, content: str, node: str = "calling_agent"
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


def calling_agent_node(state: AgentState) -> dict[str, Any]:
    """Agent 1: Handles outbound IVR greeting, key presses (1/2/3/wrong key), no-answer, and DND opt-out."""
    customer = state.get("customer_profile") or {}
    appointment = state.get("appointment_record") or {}
    history = list(state.get("conversation_history") or [])
    logs = list(state.get("node_logs") or [])
    raw_input = (state.get("customer_response") or "").strip()
    simulate_no_answer = bool(state.get("simulate_no_answer"))
    action_type = state.get("action_type", "call_turn")

    # Respect DND opt-out before attempting any outbound call
    if customer.get("dnd_opt_out"):
        reply = (
            "Outbound call blocked: this customer has opted out (Do Not Call / DND active). "
            "No outbound contact will be made."
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "blocked_dnd"})
        return {
            "call_status": "do_not_call",
            "intent": "do_not_call",
            "next_node": "save_results",
            "agent_reply": reply,
            "conversation_history": history,
            "scheduling_decision": {
                "customer_id": state["customer_id"],
                "decision": "do_not_call",
                "technician_id": None,
                "time_slot": None,
                "reason": "Customer previously requested Do Not Call; outbound call prevented.",
            },
            "node_logs": logs,
            "persist_response_type": "do_not_call",
        }

    # If invoked from detail/rag turn directly, enforce state guards first
    if action_type == "detail_turn":
        appt_status = appointment.get("status", "scheduled")
        if appt_status == "no_answer":
            reply = (
                "Detail collection paused: this customer has no_answer recorded. "
                "Please place and answer the outbound confirmation call before collecting repair details."
            )
            history = _append_message(history, "agent", reply, "calling_agent")
            logs.append({"node": "calling_agent", "status": "blocked_no_answer"})
            return {
                "call_status": "no_answer",
                "next_node": "save_results",
                "agent_reply": reply,
                "conversation_history": history,
                "node_logs": logs,
                "persist_response_type": "no_answer",
            }
        if appt_status == "cancelled" and "reschedule" not in raw_input.lower() and "rebook" not in raw_input.lower():
            reply = (
                "This appointment is currently cancelled and cannot confirm details directly. "
                "Press 3 or ask to reschedule if you would like to book a new visit."
            )
            history = _append_message(history, "agent", reply, "calling_agent")
            logs.append({"node": "calling_agent", "status": "blocked_cancelled"})
            return {
                "call_status": "cancelled",
                "next_node": "save_results",
                "agent_reply": reply,
                "conversation_history": history,
                "node_logs": logs,
                "persist_response_type": "cancelled",
            }
        logs.append({"node": "calling_agent", "status": "routed_to_detail"})
        return {
            "next_node": "detail_agent",
            "node_logs": logs,
        }
    if action_type == "rag_turn":
        logs.append({"node": "calling_agent", "status": "routed_to_rag"})
        return {
            "next_node": "faq_rag_agent",
            "node_logs": logs,
        }
    if action_type == "decision_turn":
        logs.append({"node": "calling_agent", "status": "routed_to_decision"})
        return {
            "next_node": "decision_agent",
            "node_logs": logs,
        }

    # Ensure standard greeting appears at start of call
    if not history:
        history = _append_message(history, "agent", EXACT_GREETING, "calling_agent")

    # Case 2: No answer
    if simulate_no_answer or raw_input.lower() in {"no_answer", "no answer", "unanswered", "missed"}:
        reply = "Customer did not answer the confirmation call. Saved status as no_answer without proceeding to detail collection."
        history = _append_message(history, "customer", "[No Answer]", "calling_agent")
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "no_answer"})
        return {
            "call_status": "no_answer",
            "intent": "no_answer",
            "pressed_key": None,
            "next_node": "save_results",
            "agent_reply": reply,
            "conversation_history": history,
            "scheduling_decision": {
                "customer_id": state["customer_id"],
                "decision": "no_answer",
                "technician_id": None,
                "time_slot": None,
                "reason": "Customer did not answer outbound call; no technician slot locked.",
            },
            "node_logs": logs,
            "persist_response_type": "no_answer",
        }

    if raw_input:
        history = _append_message(history, "customer", raw_input, "calling_agent")

    lang = state.get("language") or detect_language(raw_input) or customer.get("preferred_language", "English")

    # Case 8: Do Not Call / opt-out
    if is_dnd_request(raw_input):
        reply = (
            "Understood. We have immediately marked your number as Do Not Call (DND) and will not place "
            "future outbound calls to you."
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "do_not_call"})
        return {
            "call_status": "do_not_call",
            "intent": "do_not_call",
            "language": lang,
            "next_node": "save_results",
            "agent_reply": reply,
            "conversation_history": history,
            "scheduling_decision": {
                "customer_id": state["customer_id"],
                "decision": "do_not_call",
                "technician_id": None,
                "time_slot": None,
                "reason": "Customer requested Do Not Call; opt-out saved and future calls blocked.",
            },
            "node_logs": logs,
            "persist_response_type": "do_not_call",
        }

    # Case 6: Urgent safety issue reported directly on call
    if is_safety_critical(raw_input):
        logs.append({"node": "calling_agent", "status": "safety_routed_to_detail"})
        return {
            "call_status": "confirmed",
            "intent": "safety_check",
            "language": lang,
            "next_node": "detail_agent",
            "conversation_history": history,
            "node_logs": logs,
        }

    # Case 7 / FAQ query directly during call
    if is_faq_question(raw_input) and raw_input not in {"1", "2", "3"}:
        logs.append({"node": "calling_agent", "status": "faq_routed_to_rag"})
        return {
            "call_status": state.get("call_status") or appointment.get("status", "scheduled"),
            "intent": "faq_query",
            "language": lang,
            "next_node": "faq_rag_agent",
            "conversation_history": history,
            "node_logs": logs,
        }

    # Normalize key presses / spoken choices
    normalized = raw_input.lower()
    if normalized in {"1", "press 1", "confirm", "yes", "haan", "हां"}:
        reply = (
            f"Thank you for confirming tomorrow's {appointment.get('appliance_type', 'appliance')} repair visit! "
            "Could you please share the exact appliance problem, your address landmark, and your preferred time slot "
            "(in English, Hindi, or Hinglish)?"
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "confirmed"})
        return {
            "call_status": "confirmed",
            "intent": "confirm",
            "pressed_key": "1",
            "language": lang,
            "next_node": "detail_agent",
            "agent_reply": reply,
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "confirmed",
        }

    if is_not_home_or_cancel_change(raw_input):
        reply = (
            "Thank you for letting us know you won't be home. I have removed any confirmed hold so no technician "
            "arrives at a locked home. Would you like to reschedule for another time slot or cancel the visit?"
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "post_confirm_not_home"})
        return {
            "call_status": "rescheduled",
            "intent": "post_confirm_change",
            "pressed_key": None,
            "language": lang,
            "needs_clarification": True,
            "next_node": "decision_agent",
            "agent_reply": reply,
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "clarification",
        }

    if normalized in {"2", "press 2", "cancel"}:
        reply = "Got it. Let me cancel tomorrow's repair visit and update our technician schedule right away."
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "cancelled"})
        return {
            "call_status": "cancelled",
            "intent": "cancel",
            "pressed_key": "2",
            "language": lang,
            "next_node": "decision_agent",
            "agent_reply": reply,
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "cancelled",
        }

    if normalized in {"3", "press 3", "reschedule"}:
        reply = (
            "No problem! Let's reschedule your repair visit. Please tell me your preferred time slot "
            "(09:00-11:00, 10:00-12:00, 12:00-14:00, 14:00-16:00, or 16:00-18:00), appliance issue, "
            "and address landmark."
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "reschedule_requested"})
        return {
            "call_status": "rescheduled",
            "intent": "reschedule",
            "pressed_key": "3",
            "language": lang,
            "next_node": "detail_agent",
            "agent_reply": reply,
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "rescheduled",
        }

    # Case 1: Wrong key (e.g., presses 7, 9, 0, *)
    if re.fullmatch(r"[0-9\*\#]+", raw_input) or len(raw_input) <= 3:
        retries = int(state.get("retry_count") or 0) + 1
        reply = (
            f"Invalid option '{raw_input}'. Please press 1 to confirm tomorrow's visit, "
            "2 to cancel, or 3 to reschedule."
        )
        history = _append_message(history, "agent", reply, "calling_agent")
        logs.append({"node": "calling_agent", "status": "wrong_key", "key": raw_input})
        return {
            "call_status": "wrong_key",
            "intent": "wrong_key",
            "pressed_key": raw_input,
            "retry_count": retries,
            "language": lang,
            "next_node": "save_results",
            "agent_reply": reply,
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "wrong_key",
        }

    # Free-text response passed straight to detail collection
    logs.append({"node": "calling_agent", "status": "freetext_routed_to_detail"})
    return {
        "call_status": state.get("call_status") or "confirmed",
        "intent": state.get("intent") or "confirm",
        "language": lang,
        "next_node": "detail_agent",
        "conversation_history": history,
        "node_logs": logs,
    }
