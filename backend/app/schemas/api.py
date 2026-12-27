from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.agent import ExtractedRepairDetails, RAGAnswerResult, SchedulingDecision

ID_REGEX = r"^[A-Za-z0-9\-_]{1,32}$"


class CallStartRequest(BaseModel):
    customer_id: str = Field(..., min_length=1, max_length=32, pattern=ID_REGEX)
    appointment_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)


class CallSimulateRequest(BaseModel):
    customer_id: str = Field(..., min_length=1, max_length=32, pattern=ID_REGEX)
    appointment_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    customer_input: str = Field(default="", max_length=2000)
    simulate_no_answer: bool = False
    language: Literal["English", "Hindi", "Hinglish"] | None = None


class DetailCollectRequest(BaseModel):
    customer_id: str = Field(..., min_length=1, max_length=32, pattern=ID_REGEX)
    appointment_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    message: str = Field(..., min_length=1, max_length=2000)
    input_mode: Literal["text", "voice"] = "text"
    prior_intent: str | None = Field(default=None, max_length=64)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must not be blank or whitespace-only")
        return stripped


class ScheduleAssignRequest(BaseModel):
    customer_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    appointment_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    waiting_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    preferred_time_slot: str | None = Field(default=None, max_length=32)
    technician_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    action: Literal["assign", "promote_waitlist", "auto_backfill"] = "assign"


class RAGQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    customer_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    appointment_id: str | None = Field(default=None, min_length=1, max_length=32, pattern=ID_REGEX)
    top_k: int = Field(default=3, ge=1, le=6)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question must not be blank or whitespace-only")
        return stripped


class HandoffUpdateRequest(BaseModel):
    review_status: Literal["pending", "in_review", "resolved", "dismissed"]
    resolution_notes: str | None = Field(default=None, max_length=1000)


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
