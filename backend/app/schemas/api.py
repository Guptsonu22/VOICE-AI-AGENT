from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.agent import ExtractedRepairDetails, RAGAnswerResult, SchedulingDecision


class CallStartRequest(BaseModel):
    customer_id: str = Field(..., min_length=1)
    appointment_id: str | None = None


class CallSimulateRequest(BaseModel):
    customer_id: str = Field(..., min_length=1)
    appointment_id: str | None = None
    customer_input: str = ""
    simulate_no_answer: bool = False
    language: Literal["English", "Hindi", "Hinglish"] | None = None


class DetailCollectRequest(BaseModel):
    customer_id: str = Field(..., min_length=1)
    appointment_id: str | None = None
    message: str = Field(..., min_length=1)
    input_mode: Literal["text", "voice"] = "text"
    prior_intent: str | None = None


class ScheduleAssignRequest(BaseModel):
    customer_id: str | None = None
    appointment_id: str | None = None
    waiting_id: str | None = None
    preferred_time_slot: str | None = None
    technician_id: str | None = None
    action: Literal["assign", "promote_waitlist", "auto_backfill"] = "assign"


class RAGQueryRequest(BaseModel):
    question: str = Field(..., min_length=1)
    customer_id: str | None = None
    appointment_id: str | None = None
    top_k: int = Field(default=3, ge=1, le=6)


class HandoffUpdateRequest(BaseModel):
    review_status: Literal["pending", "in_review", "resolved", "dismissed"]
    resolution_notes: str | None = None


class AgentTurnResponse(BaseModel):
    customer_id: str
    appointment_id: str
    call_status: str
    agent_message: str
    next_node: str
    urgency: str = "normal"
    needs_clarification: bool = False
    extracted_details: ExtractedRepairDetails | None = None
    faq_answer: RAGAnswerResult | None = None
    scheduling_decision: SchedulingDecision | None = None
    human_handoff: dict[str, Any] | None = None
    conversation_history: list[dict[str, Any]] = Field(default_factory=list)
    trace_id: str
    langsmith_enabled: bool = False
    llm_mode: str = "fallback"
    error_message: str | None = None
