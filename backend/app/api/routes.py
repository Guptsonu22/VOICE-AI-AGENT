from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request, status

from app.api.security import verify_api_auth
from app.config.settings import Settings, get_settings
from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository
from app.database.seed import reset_all_demo_data
from app.rag.knowledge_base import RepairKnowledgeBase, get_knowledge_base
from app.schemas.api import (
    ID_REGEX,
    AgentTurnResponse,
    CallSimulateRequest,
    CallStartRequest,
    DetailCollectRequest,
    HandoffUpdateRequest,
    RAGQueryRequest,
    ScheduleAssignRequest,
)
from app.services.orchestrator import VoiceAgentOrchestrator

router = APIRouter(
    prefix="/api",
    tags=["Shramii Voice AI Agent"],
    dependencies=[Depends(verify_api_auth)],
)


def get_pg(request: Request) -> PostgresRepository:
    return request.app.state.pg_repo


def get_mongo(request: Request) -> MongoRepository:
    return request.app.state.mongo_repo


def get_orchestrator(request: Request) -> VoiceAgentOrchestrator:
    return request.app.state.orchestrator


@router.get("/health")
async def health_check(
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    pg_health = pg_repo.health_check()
    mongo_health = await mongo_repo.health_check()
    overall = (
        "healthy"
        if pg_health.get("status") == "healthy" and mongo_health.get("status") == "healthy"
        else "degraded"
    )
    return {
        "status": overall,
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "databases": {
            "postgresql": pg_health,
            "mongodb": mongo_health,
        },
        "ai": {
            "llm_provider": settings.llm_provider,
            "llm_mode": "openai" if settings.llm_enabled else "deterministic_fallback",
            "openai_model": settings.openai_model,
        },
        "langsmith": {
            "tracing_v2_configured": settings.langchain_tracing_v2,
            "api_key_present": settings.langsmith_enabled,
            "project": settings.langchain_project,
        },
    }


@router.post("/reset-demo-data")
async def reset_demo_data_endpoint(
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    counts = await reset_all_demo_data(pg_repo, mongo_repo)
    return {
        "status": "reset_complete",
        "message": "PostgreSQL and MongoDB reset to deterministic 10-visit, 3-technician, 4-waitlist demo state.",
        "counts": counts,
    }


@router.get("/dashboard/overview")
async def get_dashboard_overview(
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    stats = pg_repo.get_overview_stats()
    recent_logs = await mongo_repo.list_decision_logs(limit=8)
    return {
        **stats,
        "recent_decisions": recent_logs,
    }


@router.get("/customers")
async def list_customers(pg_repo: PostgresRepository = Depends(get_pg)) -> list[dict[str, Any]]:
    return pg_repo.list_customers()


@router.get("/customers/{customer_id}")
async def get_customer_detail(
    customer_id: str = Path(..., pattern=ID_REGEX),
    pg_repo: PostgresRepository = Depends(get_pg),
) -> dict[str, Any]:
    customer = pg_repo.get_customer(customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    return customer


@router.get("/technicians")
async def list_technicians(pg_repo: PostgresRepository = Depends(get_pg)) -> list[dict[str, Any]]:
    return pg_repo.list_technicians()


@router.get("/appointments")
async def list_appointments(pg_repo: PostgresRepository = Depends(get_pg)) -> list[dict[str, Any]]:
    return pg_repo.list_appointments()


@router.get("/appointments/{appointment_id}")
async def get_appointment_detail(
    appointment_id: str = Path(..., pattern=ID_REGEX),
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    appt = pg_repo.get_appointment_by_id(appointment_id)
    if not appt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
    transcript = await mongo_repo.get_transcript(appt["customer_id"], appointment_id)
    extracted = await mongo_repo.list_extracted_details(appt["customer_id"], limit=3)
    call_responses = pg_repo.list_call_responses(appt["customer_id"], limit=20)
    return {
        "appointment": appt,
        "transcript": transcript,
        "extracted_details": extracted[0] if extracted else None,
        "call_responses": call_responses,
    }


@router.post("/calls/start", response_model=AgentTurnResponse)
async def start_outbound_call(
    payload: CallStartRequest,
    orchestrator: VoiceAgentOrchestrator = Depends(get_orchestrator),
) -> AgentTurnResponse:
    try:
        return await orchestrator.start_outbound_call(
            customer_id=payload.customer_id,
            appointment_id=payload.appointment_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/calls/simulate", response_model=AgentTurnResponse)
async def simulate_call_turn(
    request: Request,
    payload: CallSimulateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    orchestrator: VoiceAgentOrchestrator = Depends(get_orchestrator),
) -> AgentTurnResponse:
    cache = request.app.state.idempotency_cache
    if idempotency_key:
        cached = cache.get(f"call:{payload.customer_id}:{idempotency_key}")
        if cached is not None:
            return AgentTurnResponse.model_validate(cached)
    try:
        result = await orchestrator.run_turn(
            customer_id=payload.customer_id,
            appointment_id=payload.appointment_id,
            action_type="call_turn",
            customer_input=payload.customer_input,
            simulate_no_answer=payload.simulate_no_answer,
            language=payload.language,
        )
        if idempotency_key:
            cache.set(f"call:{payload.customer_id}:{idempotency_key}", result.model_dump())
        return result
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/details/collect", response_model=AgentTurnResponse)
async def collect_repair_details(
    payload: DetailCollectRequest,
    orchestrator: VoiceAgentOrchestrator = Depends(get_orchestrator),
) -> AgentTurnResponse:
    try:
        return await orchestrator.run_turn(
            customer_id=payload.customer_id,
            appointment_id=payload.appointment_id,
            action_type="detail_turn",
            customer_input=payload.message,
            prior_intent=payload.prior_intent,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/schedule/technicians")
async def get_technician_schedules(
    pg_repo: PostgresRepository = Depends(get_pg),
) -> dict[str, Any]:
    grouped = pg_repo.get_technician_schedules_grouped()
    waiting_list = pg_repo.list_waiting_list()
    unassigned = [
        a
        for a in pg_repo.list_appointments()
        if a["status"] in {"scheduled", "confirmed", "rescheduled", "needs_clarification", "waiting_list"}
    ]
    return {
        **grouped,
        "waiting_list": waiting_list,
        "pending_appointments": unassigned,
    }


@router.post("/schedule/assign")
async def assign_schedule_slot(
    payload: ScheduleAssignRequest,
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    trace_id = str(uuid.uuid4())
    if payload.action == "promote_waitlist":
        if not payload.waiting_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="waiting_id is required")
        result = pg_repo.promote_specific_waitlist_tx(
            waiting_id=payload.waiting_id,
            preferred_time_slot=payload.preferred_time_slot,
            preferred_technician_id=payload.technician_id,
        )
        await mongo_repo.save_decision_log(
            {
                "trace_id": trace_id,
                "customer_id": result.get("customer_id", payload.waiting_id),
                "appointment_id": result.get("appointment_id"),
                "call_status": "assigned" if result.get("promoted") else "waiting_list",
                "decision": "assigned" if result.get("promoted") else "waiting_list",
                "technician_id": result.get("technician_id"),
                "time_slot": result.get("time_slot"),
                "reason": result.get("reason", "Waitlist promotion attempt"),
                "nodes_executed": ["decision_agent", "save_results"],
                "status": "success" if result.get("promoted") else "warning",
                "error_message": None,
            }
        )
        return {"trace_id": trace_id, **result}

    if not payload.customer_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="customer_id is required")
    appt = pg_repo.get_customer_appointment(payload.customer_id, payload.appointment_id)
    if not appt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
    if appt.get("dnd_opt_out"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Customer opted out (DND)")
    if appt.get("status") == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot assign technician to a cancelled appointment; reschedule first.",
        )
    if appt.get("urgency") == "urgent" or appt.get("status") == "human_handoff":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Urgent or human-handoff appointment must be cleared by human support before dispatch.",
        )

    slot = payload.preferred_time_slot or appt.get("preferred_time_slot") or "14:00-16:00"
    booking = pg_repo.book_technician_slot_tx(
        appointment_id=appt["appointment_id"],
        customer_id=appt["customer_id"],
        appliance_type=appt["appliance_type"],
        requested_slot=slot,
        decision_status="assigned",
        preferred_technician_id=payload.technician_id,
    )
    await mongo_repo.save_decision_log(
        {
            "trace_id": trace_id,
            "customer_id": appt["customer_id"],
            "appointment_id": appt["appointment_id"],
            "call_status": "assigned" if booking.get("booked") else appt["status"],
            "decision": "assigned" if booking.get("booked") else "waiting_list",
            "technician_id": booking.get("technician_id"),
            "time_slot": booking.get("time_slot"),
            "reason": booking.get("reason", ""),
            "nodes_executed": ["decision_agent", "save_results"],
            "status": "success" if booking.get("booked") else "warning",
            "error_message": None,
        }
    )
    return {"trace_id": trace_id, "appointment_id": appt["appointment_id"], **booking}


@router.get("/waiting-list")
async def list_waiting_list(pg_repo: PostgresRepository = Depends(get_pg)) -> list[dict[str, Any]]:
    return pg_repo.list_waiting_list()


@router.get("/handoffs")
async def list_human_handoffs(
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    pg_rows = pg_repo.list_human_handoffs()
    mongo_cases = {c["handoff_id"]: c for c in await mongo_repo.list_handoff_cases(limit=100)}
    merged = []
    for row in pg_rows:
        case = mongo_cases.get(row["handoff_id"], {})
        merged.append(
            {
                **row,
                "conversation_snapshot": case.get("conversation_snapshot", []),
            }
        )
    return {"handoffs": merged}


@router.patch("/handoffs/{handoff_id}")
async def update_human_handoff(
    payload: HandoffUpdateRequest,
    handoff_id: str = Path(..., pattern=ID_REGEX),
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    updated = pg_repo.update_human_handoff(
        handoff_id=handoff_id,
        review_status=payload.review_status,
        resolution_notes=payload.resolution_notes,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Human handoff not found")
    await mongo_repo.update_handoff_status(
        handoff_id=handoff_id,
        review_status=payload.review_status,
        resolution_notes=payload.resolution_notes,
    )
    return {"handoff": updated}


@router.get("/rag/documents")
async def list_rag_documents(
    kb: RepairKnowledgeBase = Depends(get_knowledge_base),
) -> dict[str, Any]:
    return {
        "sources": kb.raw_sources,
        "chunk_count": len(kb.chunks),
        "chunks": [
            {
                "chunk_id": c.metadata.get("chunk_id"),
                "source": c.metadata.get("source"),
                "title": c.metadata.get("title"),
                "content": c.page_content,
            }
            for c in kb.chunks
        ],
    }


@router.post("/rag/query")
async def query_rag_knowledge_base(
    payload: RAGQueryRequest,
    orchestrator: VoiceAgentOrchestrator = Depends(get_orchestrator),
    kb: RepairKnowledgeBase = Depends(get_knowledge_base),
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
) -> dict[str, Any]:
    if payload.customer_id:
        turn = await orchestrator.run_turn(
            customer_id=payload.customer_id,
            appointment_id=payload.appointment_id,
            action_type="rag_turn",
            customer_input=payload.question,
        )
        return {
            "question": payload.question,
            "answer": turn.faq_answer.answer if turn.faq_answer else turn.agent_message,
            "found_in_kb": turn.faq_answer.found_in_kb if turn.faq_answer else False,
            "escalated_to_human": turn.faq_answer.escalated_to_human if turn.faq_answer else True,
            "retrieved_context": turn.faq_answer.retrieved_context if turn.faq_answer else [],
            "confidence": turn.faq_answer.confidence if turn.faq_answer else 0.9,
            "human_handoff": turn.human_handoff,
            "trace_id": turn.trace_id,
        }

    result = kb.answer_question(payload.question, top_k=payload.top_k)
    trace_id = str(uuid.uuid4())
    handoff_row: dict[str, Any] | None = None

    if result.escalated_to_human:
        # Escalate standalone KB inquiry using default inquiry audit record on C001 if requested without customer_id
        handoff_row = pg_repo.create_human_handoff(
            customer_id="C004",
            appointment_id="A004",
            reason_category="unknown_faq_pricing",
            urgency="normal",
            decision_reason=f"RAG escalation for unconfirmed question: '{payload.question[:80]}'",
            trace_id=trace_id,
        )
        await mongo_repo.save_handoff_case(
            {
                "handoff_id": handoff_row["handoff_id"],
                "customer_id": "C004",
                "appointment_id": "A004",
                "customer_name": "Vikram Joshi",
                "appliance_type": "Microwave",
                "reason_category": "unknown_faq_pricing",
                "urgency": "normal",
                "decision_reason": handoff_row["decision_reason"],
                "review_status": "pending",
                "conversation_snapshot": [
                    {"role": "customer", "content": payload.question},
                    {"role": "agent", "content": result.answer},
                ],
                "trace_id": trace_id,
            }
        )

    await mongo_repo.save_decision_log(
        {
            "trace_id": trace_id,
            "customer_id": payload.customer_id or "KB-QUERY",
            "appointment_id": payload.appointment_id,
            "call_status": "human_handoff" if result.escalated_to_human else "answered",
            "decision": "human_handoff" if result.escalated_to_human else "faq_answered",
            "technician_id": None,
            "time_slot": None,
            "reason": result.answer,
            "nodes_executed": ["faq_rag_agent"] + (["human_handoff", "save_results"] if result.escalated_to_human else []),
            "status": "escalated" if result.escalated_to_human else "success",
            "error_message": None,
        }
    )

    return {
        **result.model_dump(),
        "human_handoff": handoff_row,
        "trace_id": trace_id,
    }


@router.get("/monitoring/logs")
async def get_monitoring_logs(
    pg_repo: PostgresRepository = Depends(get_pg),
    mongo_repo: MongoRepository = Depends(get_mongo),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    decision_logs = await mongo_repo.list_decision_logs(limit=40)
    extracted_docs = await mongo_repo.list_extracted_details(limit=15)
    transcripts = await mongo_repo.list_transcripts(limit=15)
    handoff_cases = await mongo_repo.list_handoff_cases(limit=20)
    call_responses = pg_repo.list_call_responses(limit=25)
    failed_or_escalated = [
        log for log in decision_logs if log.get("error_message") or log.get("status") in {"escalated", "warning", "blocked"}
    ]
    grouped_schedule = pg_repo.get_technician_schedules_grouped()

    return {
        "langsmith": {
            "project": settings.langchain_project,
            "tracing_v2_enabled": settings.langsmith_enabled,
            "endpoint": settings.langchain_endpoint,
            "note": (
                "LangSmith cloud tracing is active."
                if settings.langsmith_enabled
                else "LANGCHAIN_API_KEY is unset; local LangGraph trace IDs are recorded in MongoDB."
            ),
        },
        "decision_logs": decision_logs,
        "failed_or_escalated": failed_or_escalated,
        "extracted_details": extracted_docs,
        "transcripts": transcripts,
        "handoff_cases": handoff_cases,
        "recent_call_responses": call_responses,
        "demo_queries": {
            "postgres_schedule_sql": (
                "SELECT t.technician_id, t.name AS technician_name, "
                "COUNT(ts.id) FILTER (WHERE ts.status = 'booked') AS booked_slots, "
                "JSON_AGG(ts ORDER BY ts.time_slot) AS schedule "
                "FROM technicians t LEFT JOIN technician_schedules ts "
                "ON ts.technician_id = t.technician_id AND ts.scheduled_date = CURRENT_DATE + 1 "
                "AND ts.status = 'booked' GROUP BY t.technician_id, t.name ORDER BY t.technician_id;"
            ),
            "postgres_schedule_result": grouped_schedule.get("technicians", []),
            "mongodb_handoffs_query": 'db.human_handoff_cases.find({ review_status: { $in: ["pending", "in_review", "resolved"] } }).sort({ urgency: -1, created_at: -1 })',
            "mongodb_handoffs_result": handoff_cases,
        },
    }
