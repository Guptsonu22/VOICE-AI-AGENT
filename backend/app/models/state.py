from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """Shared LangGraph state flowing across Calling, Detail, RAG, Decision, Handoff, and Persistence nodes."""

    # Core required AgentState keys
    customer_id: str
    appointment_id: str
    call_status: str
    customer_response: str
    conversation_history: list[dict[str, Any]]
    extracted_details: dict[str, Any] | None
    faq_answer: dict[str, Any] | None
    urgency: str
    scheduling_decision: dict[str, Any] | None
    human_handoff: dict[str, Any] | None
    error_message: str | None

    # Routing & runtime context
    action_type: str  # "call_turn" | "detail_turn" | "rag_turn" | "decision_turn"
    intent: str
    pressed_key: str | None
    simulate_no_answer: bool
    next_node: str
    agent_reply: str
    language: str
    needs_clarification: bool
    safety_advice: str | None
    retry_count: int
    trace_id: str
    node_logs: list[dict[str, Any]]
    customer_profile: dict[str, Any]
    appointment_record: dict[str, Any]
    requested_slot: str | None
    handoff_category: str | None
    handoff_reason: str | None
    persist_response_type: str | None
