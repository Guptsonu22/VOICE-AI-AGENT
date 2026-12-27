from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ExtractedRepairDetails(BaseModel):
    """Structured extraction output produced by the Detail Collection Agent."""

    customer_id: str
    appliance_type: str = ""
    problem_description: str = ""
    address_landmark: str = ""
    preferred_time_slot: str = ""
    language: Literal["English", "Hindi", "Hinglish"] = "English"
    urgency: Literal["normal", "high", "urgent"] = "normal"
    requires_human: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    extraction_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class SchedulingDecision(BaseModel):
    """Structured decision returned by the Decision Agent."""

    customer_id: str
    decision: Literal[
        "assigned",
        "cancelled",
        "rescheduled",
        "waiting_list",
        "human_handoff",
        "no_answer",
        "do_not_call",
    ]
    technician_id: str | None = None
    time_slot: str | None = None
    reason: str
    alternative_slots: list[str] = Field(default_factory=list)
    waitlist_promotions: list[dict[str, Any]] = Field(default_factory=list)


class RAGAnswerResult(BaseModel):
    """Grounded RAG response with retrieved chunks and escalation flag."""

    question: str
    answer: str
    found_in_kb: bool
    escalated_to_human: bool
    retrieved_context: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class HumanHandoffRecord(BaseModel):
    """Escalated human handoff payload created when manual intervention is required."""

    handoff_id: str
    customer_id: str
    appointment_id: str | None = None
    reason_category: Literal[
        "urgent_safety",
        "unclear_details",
        "unknown_faq_pricing",
        "dnd_request",
        "slot_conflict",
        "customer_request",
    ]
    urgency: Literal["normal", "high", "urgent"] = "normal"
    decision_reason: str
    review_status: Literal["pending", "in_review", "resolved", "dismissed"] = "pending"
    trace_id: str | None = None
