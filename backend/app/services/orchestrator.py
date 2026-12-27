from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.agents.calling_agent import EXACT_GREETING
from app.config.settings import Settings, get_settings
from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository
from app.graph.workflow import build_voice_agent_graph
from app.models.state import AgentState
from app.rag.knowledge_base import RepairKnowledgeBase, get_knowledge_base
from app.schemas.agent import ExtractedRepairDetails, RAGAnswerResult, SchedulingDecision
from app.schemas.api import AgentTurnResponse


class VoiceAgentOrchestrator:
    """Coordinates LangGraph execution, database hydration, and LangSmith-tagged invocations."""

    def __init__(
        self,
        pg_repo: PostgresRepository,
        mongo_repo: MongoRepository,
        settings: Settings | None = None,
        kb: RepairKnowledgeBase | None = None,
    ) -> None:
        self.pg_repo = pg_repo
        self.mongo_repo = mongo_repo
        self.settings = settings or get_settings()
        self.kb = kb or get_knowledge_base()
        self.graph = build_voice_agent_graph(pg_repo, mongo_repo)

    async def start_outbound_call(
        self, customer_id: str, appointment_id: str | None = None
    ) -> AgentTurnResponse:
        appt = self.pg_repo.get_customer_appointment(customer_id, appointment_id)
        if not appt:
            raise ValueError(f"No appointment found for customer {customer_id}")

        resolved_appt_id = appt["appointment_id"]
        trace_id = str(uuid.uuid4())
        now = datetime.now(UTC).isoformat()

        if appt.get("dnd_opt_out"):
            blocked_msg = (
                "Outbound call blocked: this customer has opted out (Do Not Call / DND active). "
                "No call was initiated."
            )
            history = await self.mongo_repo.get_transcript(customer_id, resolved_appt_id)
            history.append({"role": "agent", "node": "calling_agent", "content": blocked_msg, "timestamp": now})
            await self.mongo_repo.save_transcript(
                customer_id, resolved_appt_id, "do_not_call", appt.get("preferred_language", "English"), history
            )
            await self.mongo_repo.save_decision_log(
                {
                    "trace_id": trace_id,
                    "customer_id": customer_id,
                    "appointment_id": resolved_appt_id,
                    "call_status": "do_not_call",
                    "decision": "do_not_call",
                    "technician_id": None,
                    "time_slot": None,
                    "reason": "DND opt-out active; outbound call blocked.",
                    "nodes_executed": ["calling_agent"],
                    "status": "blocked",
                    "error_message": None,
                }
            )
            return AgentTurnResponse(
                customer_id=customer_id,
                appointment_id=resolved_appt_id,
                call_status="do_not_call",
                agent_message=blocked_msg,
                next_node="save_results",
                scheduling_decision=SchedulingDecision(
                    customer_id=customer_id,
                    decision="do_not_call",
                    reason="Customer has DND opt-out enabled; outbound call blocked.",
                ),
                conversation_history=history,
                trace_id=trace_id,
                langsmith_enabled=self.settings.langsmith_enabled,
                llm_mode="openai" if self.settings.llm_enabled else "fallback",
            )

        history = [
            {
                "role": "agent",
                "node": "calling_agent",
                "content": EXACT_GREETING,
                "timestamp": now,
            }
        ]
        await self.mongo_repo.save_transcript(
            customer_id=customer_id,
            appointment_id=resolved_appt_id,
            call_status="awaiting_key",
            language=appt.get("preferred_language", "English"),
            messages=history,
        )

        return AgentTurnResponse(
            customer_id=customer_id,
            appointment_id=resolved_appt_id,
            call_status="awaiting_key",
            agent_message=EXACT_GREETING,
            next_node="calling_agent",
            conversation_history=history,
            trace_id=trace_id,
            langsmith_enabled=self.settings.langsmith_enabled,
            llm_mode="openai" if self.settings.llm_enabled else "fallback",
        )

    async def run_turn(
        self,
        customer_id: str,
        action_type: str,
        customer_input: str = "",
        appointment_id: str | None = None,
        simulate_no_answer: bool = False,
        language: str | None = None,
        prior_intent: str | None = None,
    ) -> AgentTurnResponse:
        appt = self.pg_repo.get_customer_appointment(customer_id, appointment_id)
        if not appt:
            raise ValueError(f"No appointment found for customer {customer_id}")

        resolved_appt_id = appt["appointment_id"]
        trace_id = str(uuid.uuid4())
        history = await self.mongo_repo.get_transcript(customer_id, resolved_appt_id)
        prior_extracted_docs = await self.mongo_repo.list_extracted_details(customer_id, limit=1)
        prior_extracted = None
        if prior_extracted_docs and appt.get("status") in {"confirmed", "rescheduled", "needs_clarification"}:
            doc = prior_extracted_docs[0]
            if doc.get("appointment_id") == resolved_appt_id:
                prior_extracted = {
                    k: doc.get(k)
                    for k in (
                        "customer_id",
                        "appliance_type",
                        "problem_description",
                        "address_landmark",
                        "preferred_time_slot",
                        "language",
                        "urgency",
                        "requires_human",
                        "missing_fields",
                        "extraction_confidence",
                    )
                    if k in doc
                }

        customer_profile = {
            "customer_id": appt["customer_id"],
            "name": appt["customer_name"],
            "phone": appt["customer_phone"],
            "address": appt["address"],
            "address_landmark": appt["address_landmark"],
            "preferred_language": appt["preferred_language"],
            "dnd_opt_out": appt["dnd_opt_out"],
        }

        initial_state: AgentState = {
            "customer_id": customer_id,
            "appointment_id": resolved_appt_id,
            "call_status": appt["status"],
            "customer_response": customer_input,
            "conversation_history": history,
            "extracted_details": prior_extracted,
            "faq_answer": None,
            "urgency": appt.get("urgency", "normal"),
            "scheduling_decision": None,
            "human_handoff": None,
            "error_message": None,
            "action_type": action_type,
            "intent": prior_intent or ("reschedule" if appt.get("status") == "rescheduled" else "confirm"),
            "simulate_no_answer": simulate_no_answer,
            "language": language or appt.get("preferred_language", "English"),
            "needs_clarification": False,
            "trace_id": trace_id,
            "node_logs": [],
            "customer_profile": customer_profile,
            "appointment_record": appt,
        }

        config: dict[str, Any] = {
            "configurable": {"thread_id": f"{customer_id}:{resolved_appt_id}:{trace_id}"},
            "run_id": trace_id,
            "run_name": f"shramii_{action_type}_{customer_id}",
            "tags": ["shramii-voice-ai", action_type, customer_id],
            "metadata": {"customer_id": customer_id, "appointment_id": resolved_appt_id},
        }

        final_state = await self.graph.ainvoke(initial_state, config=config)

        extracted_model = (
            ExtractedRepairDetails.model_validate(final_state["extracted_details"])
            if final_state.get("extracted_details")
            else None
        )
        faq_model = (
            RAGAnswerResult.model_validate(final_state["faq_answer"])
            if final_state.get("faq_answer")
            else None
        )
        decision_model = (
            SchedulingDecision.model_validate(final_state["scheduling_decision"])
            if final_state.get("scheduling_decision")
            else None
        )

        return AgentTurnResponse(
            customer_id=customer_id,
            appointment_id=resolved_appt_id,
            call_status=final_state.get("call_status", appt["status"]),
            agent_message=final_state.get("agent_reply", ""),
            next_node=final_state.get("next_node", "save_results"),
            urgency=final_state.get("urgency", "normal"),
            needs_clarification=bool(final_state.get("needs_clarification")),
            extracted_details=extracted_model,
            faq_answer=faq_model,
            scheduling_decision=decision_model,
            human_handoff=final_state.get("human_handoff"),
            conversation_history=list(final_state.get("conversation_history") or []),
            trace_id=trace_id,
            langsmith_enabled=self.settings.langsmith_enabled,
            llm_mode="openai" if self.settings.llm_enabled else "fallback",
            error_message=final_state.get("error_message"),
        )
