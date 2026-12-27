from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from datetime import UTC, datetime
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in doc.items():
        if k == "_id":
            out[k] = str(v)
        elif isinstance(v, datetime):
            out[k] = v.isoformat()
        elif isinstance(v, list):
            out[k] = [_serialize_doc(i) if isinstance(i, dict) else i for i in v]
        elif isinstance(v, dict):
            out[k] = _serialize_doc(v)
        else:
            out[k] = v
    return out


class MongoRepository:
    """Async MongoDB repository storing transcripts, extracted JSON, agent logs, and handoff snapshots."""

    def __init__(self, mongodb_uri: str | None = None, db_name: str | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.mongodb_uri = mongodb_uri or self.settings.mongodb_uri
        self.db_name = db_name or self.settings.mongo_db
        self._client: AsyncIOMotorClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    def _get_db(self) -> AsyncIOMotorDatabase:
        loop = asyncio.get_running_loop()
        if self._client is None or self._client_loop is not loop:
            if self._client is not None:
                with contextlib.suppress(Exception):
                    self._client.close()
            self._client = AsyncIOMotorClient(self.mongodb_uri, serverSelectionTimeoutMS=3000)
            self._client_loop = loop
        return self._client[self.db_name]

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._client_loop = None

    async def health_check(self) -> dict[str, Any]:
        try:
            db = self._get_db()
            res = await db.command("ping")
            return {"status": "healthy" if res.get("ok") == 1 else "unhealthy"}
        except Exception as exc:
            logger.exception("MongoDB health check failed")
            return {"status": "unhealthy", "error": str(exc)}

    async def ensure_indexes(self) -> None:
        db = self._get_db()
        await db.call_transcripts.create_index([("customer_id", 1), ("updated_at", -1)])
        await db.call_transcripts.create_index([("appointment_id", 1)])
        await db.extracted_customer_details.create_index([("customer_id", 1), ("created_at", -1)])
        await db.agent_decision_logs.create_index([("created_at", -1)])
        await db.agent_decision_logs.create_index([("decision", 1), ("created_at", -1)])
        await db.human_handoff_cases.create_index([("handoff_id", 1)], unique=True)
        await db.human_handoff_cases.create_index([("review_status", 1), ("urgency", 1), ("created_at", -1)])

    async def reset_demo_data(self) -> dict[str, int]:
        db = self._get_db()
        for coll in (
            "call_transcripts",
            "extracted_customer_details",
            "agent_decision_logs",
            "human_handoff_cases",
        ):
            await db[coll].delete_many({})
        await self.ensure_indexes()

        mock_path = self.settings.data_dir / "mock_customers.json"
        data = json.loads(mock_path.read_text(encoding="utf-8"))
        now = _utc_now()

        # Seed sample documents for C005, C010 so MongoDB already shows realistic history on launch
        await db.call_transcripts.insert_many(
            [
                {
                    "customer_id": "C005",
                    "appointment_id": "A005",
                    "call_status": "confirmed",
                    "language": "English",
                    "messages": [
                        {
                            "role": "agent",
                            "node": "calling_agent",
                            "content": "Hello! This is the Home Appliance Repair Service. Your repair visit is scheduled for tomorrow. Press 1 to confirm, 2 to cancel, or 3 to reschedule.",
                            "timestamp": now.isoformat(),
                        },
                        {"role": "customer", "node": "calling_agent", "content": "1", "timestamp": now.isoformat()},
                        {
                            "role": "agent",
                            "node": "decision_agent",
                            "content": "Confirmed! Technician T001 (Rajesh Kumar) is assigned for 10:00-12:00 tomorrow.",
                            "timestamp": now.isoformat(),
                        },
                    ],
                    "updated_at": now,
                },
                {
                    "customer_id": "C010",
                    "appointment_id": "A010",
                    "call_status": "human_handoff",
                    "language": "English",
                    "messages": [
                        {
                            "role": "agent",
                            "node": "calling_agent",
                            "content": "Hello! This is the Home Appliance Repair Service. Your repair visit is scheduled for tomorrow. Press 1 to confirm, 2 to cancel, or 3 to reschedule.",
                            "timestamp": now.isoformat(),
                        },
                        {"role": "customer", "node": "calling_agent", "content": "1", "timestamp": now.isoformat()},
                        {
                            "role": "customer",
                            "node": "detail_agent",
                            "content": "Slight spark observed near power cord plug",
                            "timestamp": now.isoformat(),
                        },
                        {
                            "role": "agent",
                            "node": "human_handoff",
                            "content": "Please switch off and unplug the microwave immediately if it is safe to do so. I am connecting you with our human support specialist.",
                            "timestamp": now.isoformat(),
                        },
                    ],
                    "updated_at": now,
                },
            ]
        )

        await db.extracted_customer_details.insert_one(
            {
                "customer_id": "C005",
                "appointment_id": "A005",
                "appliance_type": "Washing Machine",
                "problem_description": "Front-load washer showing E18 drainage error",
                "address_landmark": "Near Indiranagar BDA Complex",
                "preferred_time_slot": "10:00-12:00",
                "language": "English",
                "urgency": "normal",
                "requires_human": False,
                "missing_fields": [],
                "extraction_confidence": 0.96,
                "trace_id": "seed-trace-c005",
                "created_at": now,
            }
        )

        await db.agent_decision_logs.insert_many(
            [
                {
                    "trace_id": "seed-trace-c005",
                    "customer_id": "C005",
                    "appointment_id": "A005",
                    "call_status": "confirmed",
                    "decision": "assigned",
                    "technician_id": "T001",
                    "time_slot": "10:00-12:00",
                    "reason": "Appointment confirmed and specialist T001 assigned.",
                    "nodes_executed": ["calling_agent", "decision_agent", "save_results"],
                    "status": "success",
                    "error_message": None,
                    "created_at": now,
                },
                {
                    "trace_id": "seed-trace-c010",
                    "customer_id": "C010",
                    "appointment_id": "A010",
                    "call_status": "human_handoff",
                    "decision": "human_handoff",
                    "technician_id": None,
                    "time_slot": None,
                    "reason": "Safety-critical electrical spark reported near microwave power cord; escalated immediately.",
                    "nodes_executed": ["calling_agent", "detail_agent", "human_handoff", "save_results"],
                    "status": "escalated",
                    "error_message": None,
                    "created_at": now,
                },
            ]
        )

        await db.human_handoff_cases.insert_one(
            {
                "handoff_id": "HH-SEED-010",
                "customer_id": "C010",
                "appointment_id": "A010",
                "customer_name": "Arjun Malhotra",
                "appliance_type": "Microwave",
                "reason_category": "urgent_safety",
                "urgency": "urgent",
                "decision_reason": "Safety-critical electrical spark reported near microwave power cord; escalated immediately.",
                "review_status": "pending",
                "conversation_snapshot": [
                    {"role": "customer", "content": "Slight spark observed near power cord plug"}
                ],
                "trace_id": "seed-trace-c010",
                "created_at": now,
                "updated_at": now,
            }
        )

        return {"seeded_customers_context": len(data["customers"])}

    async def ensure_seeded_if_empty(self) -> None:
        db = self._get_db()
        await self.ensure_indexes()
        cnt = await db.agent_decision_logs.count_documents({})
        if cnt == 0:
            await self.reset_demo_data()

    async def get_transcript(self, customer_id: str, appointment_id: str) -> list[dict[str, Any]]:
        db = self._get_db()
        doc = await db.call_transcripts.find_one(
            {"customer_id": customer_id, "appointment_id": appointment_id}
        )
        if not doc:
            return []
        return list(doc.get("messages", []))

    async def save_transcript(
        self,
        customer_id: str,
        appointment_id: str,
        call_status: str,
        language: str,
        messages: list[dict[str, Any]],
    ) -> None:
        db = self._get_db()
        await db.call_transcripts.update_one(
            {"customer_id": customer_id, "appointment_id": appointment_id},
            {
                "$set": {
                    "customer_id": customer_id,
                    "appointment_id": appointment_id,
                    "call_status": call_status,
                    "language": language,
                    "messages": messages,
                    "updated_at": _utc_now(),
                }
            },
            upsert=True,
        )

    async def save_extracted_details(
        self,
        appointment_id: str,
        details: dict[str, Any],
        raw_utterance: str,
        trace_id: str,
    ) -> None:
        db = self._get_db()
        doc = {
            **details,
            "appointment_id": appointment_id,
            "raw_utterance": raw_utterance,
            "trace_id": trace_id,
            "created_at": _utc_now(),
        }
        await db.extracted_customer_details.insert_one(doc)

    async def save_decision_log(self, log_doc: dict[str, Any]) -> None:
        db = self._get_db()
        await db.agent_decision_logs.insert_one({**log_doc, "created_at": _utc_now()})

    async def save_handoff_case(self, case_doc: dict[str, Any]) -> None:
        db = self._get_db()
        now = _utc_now()
        await db.human_handoff_cases.update_one(
            {"handoff_id": case_doc["handoff_id"]},
            {"$set": {**case_doc, "updated_at": now}, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )

    async def update_handoff_status(
        self, handoff_id: str, review_status: str, resolution_notes: str | None = None
    ) -> None:
        db = self._get_db()
        update: dict[str, Any] = {"review_status": review_status, "updated_at": _utc_now()}
        if resolution_notes is not None:
            update["resolution_notes"] = resolution_notes
        await db.human_handoff_cases.update_one({"handoff_id": handoff_id}, {"$set": update})

    async def list_decision_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        db = self._get_db()
        cursor = db.agent_decision_logs.find().sort("created_at", -1).limit(limit)
        return [_serialize_doc(doc) async for doc in cursor]

    async def list_extracted_details(self, customer_id: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        db = self._get_db()
        query = {"customer_id": customer_id} if customer_id else {}
        cursor = db.extracted_customer_details.find(query).sort("created_at", -1).limit(limit)
        return [_serialize_doc(doc) async for doc in cursor]

    async def list_handoff_cases(self, limit: int = 50) -> list[dict[str, Any]]:
        db = self._get_db()
        cursor = db.human_handoff_cases.find().sort("created_at", -1).limit(limit)
        return [_serialize_doc(doc) async for doc in cursor]

    async def list_transcripts(self, limit: int = 25) -> list[dict[str, Any]]:
        db = self._get_db()
        cursor = db.call_transcripts.find().sort("updated_at", -1).limit(limit)
        return [_serialize_doc(doc) async for doc in cursor]
