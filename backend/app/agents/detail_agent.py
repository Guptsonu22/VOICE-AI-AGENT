from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.models.state import AgentState
from app.services.llm_service import (
    LLMExtractionService,
    canonicalize_time_slot,
    detect_language,
    is_ambiguous_time_request,
    is_dnd_request,
    is_faq_question,
    is_not_home_or_cancel_change,
    is_prompt_injection,
    is_safety_critical,
)


def _append_message(
    history: list[dict[str, Any]], role: str, content: str, node: str = "detail_agent"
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


def detail_agent_node(state: AgentState) -> dict[str, Any]:
    """Agent 2: Collects appliance issue, landmark, and preferred slot in Hindi/English/Hinglish with safety & ambiguity checks."""
    raw_input = (state.get("customer_response") or "").strip()
    history = list(state.get("conversation_history") or [])
    logs = list(state.get("node_logs") or [])
    appointment = state.get("appointment_record") or {}
    customer = state.get("customer_profile") or {}
    existing = state.get("extracted_details") or None
    action_type = state.get("action_type", "detail_turn")

    # On initial Press 1 or Press 3 (without additional free-text details yet), ask follow-up and pause cleanly
    if action_type == "call_turn" and raw_input.lower() in {"1", "3", "press 1", "press 3", "confirm", "reschedule"}:
        logs.append({"node": "detail_agent", "status": "awaiting_customer_details"})
        return {
            "needs_clarification": True,
            "next_node": "save_results",
            "node_logs": logs,
        }

    # Record customer utterance when arriving via detail_turn
    if action_type == "detail_turn" and raw_input:
        history = _append_message(history, "customer", raw_input, "detail_agent")

    lang = detect_language(raw_input) if raw_input else (state.get("language") or customer.get("preferred_language", "English"))

    # Phase 5/7 Security: Block prompt override or secret-exfiltration attempts safely
    if is_prompt_injection(raw_input):
        reply = (
            "I can only assist with scheduling your home appliance repair visit. "
            "I am connecting you with our support team to assist further."
        )
        history = _append_message(history, "agent", reply, "detail_agent")
        logs.append({"node": "detail_agent", "status": "prompt_injection_blocked"})
        return {
            "call_status": "human_handoff",
            "language": lang,
            "agent_reply": reply,
            "handoff_category": "customer_request",
            "handoff_reason": "Untrusted instruction-override / out-of-scope prompt detected and escalated safely.",
            "next_node": "human_handoff",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "clarification",
        }

    # Case 8: Customer asks not to be called during detail collection
    if is_dnd_request(raw_input):
        reply = (
            "Understood. We have enabled Do Not Call (DND) on your profile and cancelled automated follow-ups."
        )
        history = _append_message(history, "agent", reply, "detail_agent")
        logs.append({"node": "detail_agent", "status": "do_not_call"})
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
                "reason": "Customer requested Do Not Call during follow-up; opt-out saved.",
            },
            "node_logs": logs,
            "persist_response_type": "do_not_call",
        }

    # Case 6: Safety-critical issue (burning smell, smoke, sparks) -> immediate human handoff, DO NOT diagnose
    if is_safety_critical(raw_input):
        extractor = LLMExtractionService()
        extracted = extractor.extract_repair_details(
            customer_id=state["customer_id"],
            user_text=raw_input,
            existing_details=existing,
            known_appliance=appointment.get("appliance_type", ""),
        )
        extracted.urgency = "urgent"
        extracted.requires_human = True

        if lang == "Hindi":
            advice = (
                "सुरक्षा चेतावनी: कृपया यदि सुरक्षित हो तो तुरंत उपकरण का स्विच बंद करें और प्लग निकाल दें। "
                "कृपया स्वयं जांच या मरम्मत न करें। मैं आपको तुरंत हमारी मानव सहायता टीम से जोड़ रहा हूं।"
            )
        elif lang == "Hinglish":
            advice = (
                "Safety alert: Agar safe ho toh kripya appliance ka switch turant band karein aur plug nikal dein. "
                "Khud repair ya check karne ki koshish na karein. Main aapko turant human support team se connect kar raha hoon."
            )
        else:
            advice = (
                "Safety alert: Please switch off the power supply and unplug the appliance immediately if it is safe to do so. "
                "I will not attempt to diagnose this remotely and am connecting you immediately with our human support specialist."
            )

        history = _append_message(history, "agent", advice, "detail_agent")
        logs.append({"node": "detail_agent", "status": "urgent_safety_detected"})
        return {
            "call_status": "human_handoff",
            "urgency": "urgent",
            "language": lang,
            "safety_advice": advice,
            "agent_reply": advice,
            "extracted_details": extracted.model_dump(),
            "handoff_category": "urgent_safety",
            "handoff_reason": f"Safety-critical hazard reported ('{raw_input[:90]}'); advised power-off and escalated immediately.",
            "next_node": "human_handoff",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "detail_update",
        }

    # Case 3: Post-confirmation change ("Actually, I will not be home")
    if is_not_home_or_cancel_change(raw_input):
        reply = (
            "Thank you for letting us know you won't be home. I have removed the confirmed status so no technician "
            "arrives at a locked home. Would you like to reschedule for another date/slot, or cancel the visit?"
        )
        history = _append_message(history, "agent", reply, "detail_agent")
        logs.append({"node": "detail_agent", "status": "post_confirm_not_home"})
        return {
            "call_status": "rescheduled",
            "intent": "post_confirm_change",
            "language": lang,
            "needs_clarification": True,
            "agent_reply": reply,
            "next_node": "decision_agent",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "clarification",
        }

    # Case 7: Customer asks an FAQ or pricing question mid-conversation
    if is_faq_question(raw_input):
        logs.append({"node": "detail_agent", "status": "routed_to_faq_rag"})
        return {
            "intent": "faq_query",
            "language": lang,
            "next_node": "faq_rag_agent",
            "conversation_history": history,
            "node_logs": logs,
        }

    # Run structured extraction (ChatOpenAI structured output or deterministic multilingual fallback)
    extractor = LLMExtractionService()
    extracted = extractor.extract_repair_details(
        customer_id=state["customer_id"],
        user_text=raw_input,
        existing_details=existing,
        known_appliance=appointment.get("appliance_type", ""),
    )

    # Case 4: Ambiguous time request ("Come sometime after lunch, maybe")
    if is_ambiguous_time_request(raw_input):
        reply = (
            "I see you mentioned a flexible afternoon preference, but I cannot lock an uncertain slot. "
            "Could you confirm an exact 2-hour window (for example, 12:00-14:00 or 14:00-16:00), "
            "or should I flag this for a human coordinator to call you back?"
        )
        history = _append_message(history, "agent", reply, "detail_agent")
        logs.append({"node": "detail_agent", "status": "ambiguous_time_detected"})
        return {
            "call_status": "needs_clarification",
            "language": extracted.language,
            "urgency": extracted.urgency,
            "needs_clarification": True,
            "extracted_details": extracted.model_dump(),
            "agent_reply": reply,
            "handoff_category": "unclear_details",
            "handoff_reason": f"Ambiguous preferred time '{raw_input[:80]}' requires exact slot clarification or human review.",
            "next_node": "human_handoff",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "clarification",
        }

    # Check if any required detail fields remain missing
    if extracted.missing_fields:
        missing_readable = ", ".join(f.replace("_", " ") for f in extracted.missing_fields)
        if extracted.language == "Hindi":
            reply = (
                f"धन्यवाद। कृपया बाकी जानकारी भी बताएं ({missing_readable}) ताकि हम सही समय और टेक्नीशियन तय कर सकें।"
            )
        elif extracted.language == "Hinglish":
            reply = (
                f"Dhanyavaad! Kripya yeh details bhi share karein ({missing_readable}) taaki hum technician slot confirm kar sakein."
            )
        else:
            reply = (
                f"Thanks! Could you also share your {missing_readable} so we can finalize the technician slot?"
            )
        history = _append_message(history, "agent", reply, "detail_agent")
        logs.append({"node": "detail_agent", "status": "incomplete_details", "missing": extracted.missing_fields})
        return {
            "call_status": state.get("call_status") or "confirmed",
            "language": extracted.language,
            "urgency": extracted.urgency,
            "needs_clarification": True,
            "extracted_details": extracted.model_dump(),
            "agent_reply": reply,
            "next_node": "save_results",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "detail_update",
        }

    canonical_slot = canonicalize_time_slot(extracted.preferred_time_slot) or extracted.preferred_time_slot
    logs.append({"node": "detail_agent", "status": "details_complete", "slot": canonical_slot})

    return {
        "call_status": state.get("call_status") or "confirmed",
        "language": extracted.language,
        "urgency": extracted.urgency,
        "needs_clarification": False,
        "extracted_details": extracted.model_dump(),
        "requested_slot": canonical_slot,
        "next_node": "decision_agent",
        "conversation_history": history,
        "node_logs": logs,
        "persist_response_type": "detail_update",
    }
