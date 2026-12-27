from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.models.state import AgentState
from app.rag.knowledge_base import get_knowledge_base


def _append_message(
    history: list[dict[str, Any]], role: str, content: str, node: str = "faq_rag_agent"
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


def faq_rag_agent_node(state: AgentState) -> dict[str, Any]:
    """RAG Node: Answers customer questions strictly from faq.md/price_list.md or escalates unknown pricing/policies."""
    question = (state.get("customer_response") or "").strip()
    history = list(state.get("conversation_history") or [])
    logs = list(state.get("node_logs") or [])

    kb = get_knowledge_base()
    result = kb.answer_question(question)
    history = _append_message(history, "agent", result.answer, "faq_rag_agent")

    if result.escalated_to_human:
        logs.append({"node": "faq_rag_agent", "status": "escalated_unknown_answer"})
        return {
            "faq_answer": result.model_dump(),
            "agent_reply": result.answer,
            "call_status": "human_handoff",
            "handoff_category": "unknown_faq_pricing",
            "handoff_reason": f"Customer asked '{question[:80]}' which has no confirmed answer in the knowledge base.",
            "next_node": "human_handoff",
            "conversation_history": history,
            "node_logs": logs,
            "persist_response_type": "faq_query",
        }

    logs.append({"node": "faq_rag_agent", "status": "answered_from_kb"})
    return {
        "faq_answer": result.model_dump(),
        "agent_reply": result.answer,
        "next_node": "save_results",
        "conversation_history": history,
        "node_logs": logs,
        "persist_response_type": "faq_query",
    }
