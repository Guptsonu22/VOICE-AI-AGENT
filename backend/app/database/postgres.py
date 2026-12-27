from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import Settings, get_settings
from app.models.db_models import Base

logger = logging.getLogger(__name__)

STANDARD_TIME_SLOTS = [
    "09:00-11:00",
    "10:00-12:00",
    "12:00-14:00",
    "14:00-16:00",
    "16:00-18:00",
]


def tomorrow_date() -> date:
    return date.today() + timedelta(days=1)


class PostgresRepository:
    """Transactional PostgreSQL data access layer with anti-double-booking guarantees."""

    def __init__(self, database_url: str | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.database_url = database_url or self.settings.database_url
        self._pool: ConnectionPool | None = None
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url

    def get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(self.sqlalchemy_url, pool_pre_ping=True, future=True)
            self._session_factory = sessionmaker(bind=self._engine, autoflush=False, expire_on_commit=False)
        return self._engine

    @contextmanager
    def get_session(self) -> Iterator[Session]:
        self.get_engine()
        assert self._session_factory is not None
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_pool(self) -> ConnectionPool:
        if self._pool is None:
            self._pool = ConnectionPool(
                conninfo=self.database_url,
                min_size=1,
                max_size=10,
                kwargs={"row_factory": dict_row},
                open=True,
            )
        return self._pool

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None

    def health_check(self) -> dict[str, Any]:
        try:
            with self.get_pool().connection() as conn, conn.cursor() as cur:
                cur.execute("SELECT version() AS version, NOW() AS server_time;")
                row = cur.fetchone()
            return {"status": "healthy", "version": row["version"] if row else "unknown"}
        except Exception as exc:
            logger.exception("PostgreSQL health check failed")
            return {"status": "unhealthy", "error": str(exc)}

    def ensure_schema(self) -> None:
        # Ensure all SQLAlchemy ORM tables, constraints, and partial unique indexes exist
        Base.metadata.create_all(bind=self.get_engine(), checkfirst=True)

    def ensure_seeded_if_empty(self) -> None:
        self.ensure_schema()
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM customers;")
            row = cur.fetchone()
        if not row or row["cnt"] == 0:
            self.reset_demo_data()

    def reset_demo_data(self) -> dict[str, int]:
        """Reset all PostgreSQL tables to the deterministic mock dataset."""
        self.ensure_schema()
        mock_path = self.settings.data_dir / "mock_customers.json"
        data = json.loads(mock_path.read_text(encoding="utf-8"))
        sched_date = tomorrow_date()

        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        TRUNCATE TABLE
                            human_handoffs,
                            technician_schedules,
                            call_responses,
                            waiting_list,
                            appointments,
                            technicians,
                            customers
                        RESTART IDENTITY CASCADE;
                        """
                    )

                    for tech in data["technicians"]:
                        cur.execute(
                            """
                            INSERT INTO technicians (
                                technician_id, name, phone, specialties,
                                service_zone, max_daily_capacity, active
                            ) VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s);
                            """,
                            (
                                tech["technician_id"],
                                tech["name"],
                                tech["phone"],
                                json.dumps(tech["specialties"]),
                                tech["service_zone"],
                                tech["max_daily_capacity"],
                                tech.get("active", True),
                            ),
                        )

                    for cust in data["customers"]:
                        cur.execute(
                            """
                            INSERT INTO customers (
                                customer_id, name, phone, address, address_landmark,
                                preferred_language, dnd_opt_out
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                cust["customer_id"],
                                cust["name"],
                                cust["phone"],
                                cust["address"],
                                cust["address_landmark"],
                                cust.get("preferred_language", "English"),
                                cust.get("dnd_opt_out", False),
                            ),
                        )

                    for appt in data["appointments"]:
                        cur.execute(
                            """
                            INSERT INTO appointments (
                                appointment_id, customer_id, appliance_type, problem_description,
                                scheduled_date, preferred_time_slot, confirmed_time_slot,
                                assigned_technician_id, status, urgency, notes
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                appt["appointment_id"],
                                appt["customer_id"],
                                appt["appliance_type"],
                                appt["problem_description"],
                                sched_date,
                                appt.get("preferred_time_slot"),
                                appt.get("confirmed_time_slot"),
                                appt.get("assigned_technician_id"),
                                appt["status"],
                                appt.get("urgency", "normal"),
                                appt.get("notes"),
                            ),
                        )
                        if (
                            appt["status"] in {"confirmed", "assigned"}
                            and appt.get("assigned_technician_id")
                            and appt.get("confirmed_time_slot")
                        ):
                            cur.execute(
                                """
                                INSERT INTO technician_schedules (
                                    technician_id, appointment_id, customer_id,
                                    scheduled_date, time_slot, status, assigned_reason
                                ) VALUES (%s, %s, %s, %s, %s, 'booked', %s);
                                """,
                                (
                                    appt["assigned_technician_id"],
                                    appt["appointment_id"],
                                    appt["customer_id"],
                                    sched_date,
                                    appt["confirmed_time_slot"],
                                    f"Appointment confirmed and specialist {appt['assigned_technician_id']} assigned.",
                                ),
                            )

                    for wl in data["waiting_list"]:
                        cur.execute(
                            """
                            INSERT INTO waiting_list (
                                waiting_id, customer_id, appointment_id, appliance_type,
                                problem_description, preferred_time_slot, priority, status
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                wl["waiting_id"],
                                wl["customer_id"],
                                wl.get("appointment_id"),
                                wl["appliance_type"],
                                wl["problem_description"],
                                wl["preferred_time_slot"],
                                wl["priority"],
                                wl.get("status", "waiting"),
                            ),
                        )

                    # Seed realistic historical responses matching the non-pending mock rows
                    seed_calls = [
                        ("C005", "A005", "1", "1", "confirmed", "confirmed", "Thank you! Your Washing Machine visit is confirmed for tomorrow 10:00-12:00.", "English"),
                        ("C006", "A006", "1", "1", "confirmed", "confirmed", "Thank you! Your Air Conditioner visit is confirmed for tomorrow 10:00-12:00.", "English"),
                        ("C007", "A007", "1", "1", "confirmed", "confirmed", "Dhanyavaad! Kal 10:00-12:00 baje technician visit confirmed hai.", "Hinglish"),
                        ("C008", "A008", None, "no_answer", "no_answer", "no_answer", "No answer recorded on outbound attempt. Slot remains unconfirmed.", "English"),
                        ("C009", "A009", "2", "2", "cancelled", "cancelled", "Your appointment has been cancelled. No cancellation fee applies.", "Hindi"),
                        ("C010", "A010", "1", "Slight spark observed near power cord plug", "detail_update", "human_handoff", "Please switch off and unplug the microwave if safe. Connecting you to human support.", "English"),
                    ]
                    for row_call in seed_calls:
                        cur.execute(
                            """
                            INSERT INTO call_responses (
                                customer_id, appointment_id, pressed_key, raw_input,
                                response_type, call_status, agent_message, language
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            row_call,
                        )

                    cur.execute(
                        """
                        INSERT INTO human_handoffs (
                            handoff_id, customer_id, appointment_id, reason_category,
                            urgency, decision_reason, review_status, trace_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            "HH-SEED-010",
                            "C010",
                            "A010",
                            "urgent_safety",
                            "urgent",
                            "Safety-critical electrical spark reported near microwave power cord; escalated immediately.",
                            "pending",
                            "seed-trace-c010",
                        ),
                    )

        return {
            "customers": len(data["customers"]),
            "technicians": len(data["technicians"]),
            "appointments": len(data["appointments"]),
            "waiting_list": len(data["waiting_list"]),
        }

    def list_customers(self) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT c.*,
                           a.appointment_id,
                           a.status AS appointment_status,
                           a.appliance_type
                    FROM customers c
                    LEFT JOIN LATERAL (
                        SELECT appointment_id, status, appliance_type
                        FROM appointments
                        WHERE customer_id = c.customer_id
                        ORDER BY created_at DESC
                        LIMIT 1
                    ) a ON TRUE
                    ORDER BY c.customer_id;
                    """
            )
            return list(cur.fetchall())

    def get_customer(self, customer_id: str) -> dict[str, Any] | None:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM customers WHERE customer_id = %s;", (customer_id,))
            return cur.fetchone()

    def list_technicians(self) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM technicians ORDER BY technician_id;")
            return list(cur.fetchall())

    def get_customer_appointment(
        self, customer_id: str, appointment_id: str | None = None
    ) -> dict[str, Any] | None:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            if appointment_id:
                cur.execute(
                    """
                        SELECT a.*, c.name AS customer_name, c.phone AS customer_phone,
                               c.address, c.address_landmark, c.preferred_language, c.dnd_opt_out,
                               t.name AS technician_name
                        FROM appointments a
                        JOIN customers c ON c.customer_id = a.customer_id
                        LEFT JOIN technicians t ON t.technician_id = a.assigned_technician_id
                        WHERE a.appointment_id = %s AND a.customer_id = %s;
                        """,
                    (appointment_id, customer_id),
                )
            else:
                cur.execute(
                    """
                        SELECT a.*, c.name AS customer_name, c.phone AS customer_phone,
                               c.address, c.address_landmark, c.preferred_language, c.dnd_opt_out,
                               t.name AS technician_name
                        FROM appointments a
                        JOIN customers c ON c.customer_id = a.customer_id
                        LEFT JOIN technicians t ON t.technician_id = a.assigned_technician_id
                        WHERE a.customer_id = %s
                        ORDER BY a.created_at ASC
                        LIMIT 1;
                        """,
                    (customer_id,),
                )
            return cur.fetchone()

    def list_appointments(self) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT a.*,
                           c.name AS customer_name,
                           c.phone AS customer_phone,
                           c.address,
                           c.address_landmark,
                           c.preferred_language,
                           c.dnd_opt_out,
                           t.name AS technician_name,
                           EXISTS (
                               SELECT 1 FROM waiting_list w WHERE w.appointment_id = a.appointment_id
                           ) AS is_waitlist_promotion
                    FROM appointments a
                    JOIN customers c ON c.customer_id = a.customer_id
                    LEFT JOIN technicians t ON t.technician_id = a.assigned_technician_id
                    ORDER BY a.appointment_id;
                    """
            )
            return list(cur.fetchall())

    def get_appointment_by_id(self, appointment_id: str) -> dict[str, Any] | None:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT a.*, c.name AS customer_name, c.phone AS customer_phone,
                           c.address, c.address_landmark, c.preferred_language, c.dnd_opt_out,
                           t.name AS technician_name
                    FROM appointments a
                    JOIN customers c ON c.customer_id = a.customer_id
                    LEFT JOIN technicians t ON t.technician_id = a.assigned_technician_id
                    WHERE a.appointment_id = %s;
                    """,
                (appointment_id,),
            )
            return cur.fetchone()

    def list_call_responses(self, customer_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            if customer_id:
                cur.execute(
                    """
                        SELECT * FROM call_responses
                        WHERE customer_id = %s
                        ORDER BY created_at DESC, id DESC
                        LIMIT %s;
                        """,
                    (customer_id, limit),
                )
            else:
                cur.execute(
                    """
                        SELECT * FROM call_responses
                        ORDER BY created_at DESC, id DESC
                        LIMIT %s;
                        """,
                    (limit,),
                )
            return list(cur.fetchall())

    def record_call_response(
        self,
        customer_id: str,
        appointment_id: str,
        pressed_key: str | None,
        raw_input: str | None,
        response_type: str,
        call_status: str,
        agent_message: str,
        language: str = "English",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                        INSERT INTO call_responses (
                            customer_id, appointment_id, pressed_key, raw_input,
                            response_type, call_status, agent_message, language, trace_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING *;
                        """,
                (
                    customer_id,
                    appointment_id,
                    pressed_key,
                    raw_input,
                    response_type,
                    call_status,
                    agent_message,
                    language,
                    trace_id,
                ),
            )
            return cur.fetchone()  # type: ignore[return-value]

    def set_customer_dnd(self, customer_id: str, dnd_opt_out: bool = True) -> None:
        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                        UPDATE customers
                        SET dnd_opt_out = %s,
                            dnd_requested_at = CASE WHEN %s THEN NOW() ELSE NULL END,
                            updated_at = NOW()
                        WHERE customer_id = %s;
                        """,
                (dnd_opt_out, dnd_opt_out, customer_id),
            )

    def update_customer_landmark(self, customer_id: str, landmark: str) -> None:
        if not landmark:
            return
        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                        UPDATE customers
                        SET address_landmark = %s, updated_at = NOW()
                        WHERE customer_id = %s;
                        """,
                (landmark, customer_id),
            )

    def update_appointment_state(
        self,
        appointment_id: str,
        status: str,
        urgency: str | None = None,
        problem_description: str | None = None,
        appliance_type: str | None = None,
        preferred_time_slot: str | None = None,
        confirmed_time_slot: str | None = None,
        assigned_technician_id: str | None = None,
        clear_assignment: bool = False,
        notes: str | None = None,
    ) -> dict[str, Any] | None:
        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            if clear_assignment:
                cur.execute(
                    """
                            UPDATE technician_schedules
                            SET status = 'released', updated_at = NOW()
                            WHERE appointment_id = %s AND status = 'booked';
                            """,
                    (appointment_id,),
                )
            cur.execute(
                """
                        UPDATE appointments
                        SET status = %s,
                            urgency = COALESCE(%s, urgency),
                            problem_description = COALESCE(%s, problem_description),
                            appliance_type = COALESCE(%s, appliance_type),
                            preferred_time_slot = COALESCE(%s, preferred_time_slot),
                            confirmed_time_slot = CASE
                                WHEN %s THEN NULL
                                ELSE COALESCE(%s, confirmed_time_slot)
                            END,
                            assigned_technician_id = CASE
                                WHEN %s THEN NULL
                                ELSE COALESCE(%s, assigned_technician_id)
                            END,
                            notes = COALESCE(%s, notes),
                            updated_at = NOW()
                        WHERE appointment_id = %s
                        RETURNING *;
                        """,
                (
                    status,
                    urgency,
                    problem_description or None,
                    appliance_type or None,
                    preferred_time_slot or None,
                    clear_assignment,
                    confirmed_time_slot,
                    clear_assignment,
                    assigned_technician_id,
                    notes,
                    appointment_id,
                ),
            )
            return cur.fetchone()

    def get_technician_schedules_grouped(self, sched_date: date | None = None) -> dict[str, Any]:
        target_date = sched_date or tomorrow_date()
        with self.get_pool().connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        t.technician_id,
                        t.name AS technician_name,
                        t.phone,
                        t.specialties,
                        t.service_zone,
                        t.max_daily_capacity,
                        t.active,
                        COALESCE(
                            JSON_AGG(
                                JSON_BUILD_OBJECT(
                                    'schedule_id', ts.id,
                                    'time_slot', ts.time_slot,
                                    'appointment_id', a.appointment_id,
                                    'customer_id', c.customer_id,
                                    'customer_name', c.name,
                                    'customer_phone', c.phone,
                                    'appliance_type', a.appliance_type,
                                    'problem_description', a.problem_description,
                                    'address_landmark', c.address_landmark,
                                    'appointment_status', a.status,
                                    'urgency', a.urgency,
                                    'assigned_reason', ts.assigned_reason,
                                    'is_waitlist_promotion', EXISTS (
                                        SELECT 1 FROM waiting_list w WHERE w.appointment_id = a.appointment_id
                                    )
                                ) ORDER BY ts.time_slot
                            ) FILTER (WHERE ts.id IS NOT NULL AND ts.status = 'booked'),
                            '[]'::json
                        ) AS schedule
                    FROM technicians t
                    LEFT JOIN technician_schedules ts
                        ON ts.technician_id = t.technician_id
                        AND ts.scheduled_date = %s
                        AND ts.status = 'booked'
                    LEFT JOIN appointments a ON a.appointment_id = ts.appointment_id
                    LEFT JOIN customers c ON c.customer_id = ts.customer_id
                    GROUP BY t.technician_id, t.name, t.phone, t.specialties, t.service_zone, t.max_daily_capacity, t.active
                    ORDER BY t.technician_id;
                    """,
                    (target_date,),
                )
                techs = list(cur.fetchall())

                # Compute slot availability matrix and double-booking conflict audit
                cur.execute(
                    """
                    SELECT technician_id, time_slot, COUNT(*) AS cnt
                    FROM technician_schedules
                    WHERE scheduled_date = %s AND status = 'booked'
                    GROUP BY technician_id, time_slot
                    HAVING COUNT(*) > 1;
                    """,
                    (target_date,),
                )
                conflicts = list(cur.fetchall())

        slot_availability: dict[str, list[str]] = {}
        for slot in STANDARD_TIME_SLOTS:
            free_techs = []
            for tech in techs:
                booked_slots = {item["time_slot"] for item in tech["schedule"]}
                if (
                    tech["active"]
                    and len(tech["schedule"]) < tech["max_daily_capacity"]
                    and slot not in booked_slots
                ):
                    free_techs.append(tech["technician_id"])
            slot_availability[slot] = free_techs

        return {
            "scheduled_date": target_date.isoformat(),
            "technicians": techs,
            "slot_availability": slot_availability,
            "time_slots": STANDARD_TIME_SLOTS,
            "conflicts_detected": len(conflicts),
            "conflicts": conflicts,
        }

    def check_available_technicians(
        self,
        appliance_type: str,
        requested_slot: str,
        sched_date: date | None = None,
        exclude_appointment_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Return matching available technicians for requested_slot plus alternative open slots."""
        target_date = sched_date or tomorrow_date()
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM technicians WHERE active = TRUE ORDER BY technician_id;")
            techs = list(cur.fetchall())
            cur.execute(
                """
                    SELECT technician_id, time_slot, appointment_id
                    FROM technician_schedules
                    WHERE scheduled_date = %s AND status = 'booked';
                    """,
                (target_date,),
            )
            booked_rows = list(cur.fetchall())

        booked_by_tech: dict[str, set[str]] = {t["technician_id"]: set() for t in techs}
        for row in booked_rows:
            if exclude_appointment_id and row["appointment_id"] == exclude_appointment_id:
                continue
            booked_by_tech.setdefault(row["technician_id"], set()).add(row["time_slot"])

        matching_techs: list[dict[str, Any]] = []
        fallback_techs: list[dict[str, Any]] = []

        for tech in techs:
            used = booked_by_tech.get(tech["technician_id"], set())
            if len(used) >= tech["max_daily_capacity"]:
                continue
            if requested_slot in used:
                continue
            specs = tech.get("specialties") or []
            if not appliance_type or appliance_type in specs:
                matching_techs.append({**tech, "current_load": len(used)})
            else:
                fallback_techs.append({**tech, "current_load": len(used)})

        matching_techs.sort(key=lambda t: (t["current_load"], t["technician_id"]))
        fallback_techs.sort(key=lambda t: (t["current_load"], t["technician_id"]))

        # Find alternative slots where at least one technician (preferring specialty match) is free
        alt_slots: list[str] = []
        for slot in STANDARD_TIME_SLOTS:
            if slot == requested_slot:
                continue
            for tech in techs:
                used = booked_by_tech.get(tech["technician_id"], set())
                specs = tech.get("specialties") or []
                if (
                    len(used) < tech["max_daily_capacity"]
                    and slot not in used
                    and (not appliance_type or appliance_type in specs)
                ):
                    alt_slots.append(slot)
                    break
        if not alt_slots:
            for slot in STANDARD_TIME_SLOTS:
                if slot == requested_slot:
                    continue
                for tech in techs:
                    used = booked_by_tech.get(tech["technician_id"], set())
                    if len(used) < tech["max_daily_capacity"] and slot not in used:
                        alt_slots.append(slot)
                        break

        return (matching_techs if matching_techs else fallback_techs), alt_slots

    def book_technician_slot_tx(
        self,
        appointment_id: str,
        customer_id: str,
        appliance_type: str,
        requested_slot: str,
        decision_status: str = "assigned",
        preferred_technician_id: str | None = None,
        reason: str | None = None,
        sched_date: date | None = None,
    ) -> dict[str, Any]:
        """Atomically reserve a technician slot inside a PostgreSQL transaction."""
        target_date = sched_date or tomorrow_date()

        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    # Release any previous active slot for this appointment (for reschedules)
                    cur.execute(
                        """
                        UPDATE technician_schedules
                        SET status = 'released', updated_at = NOW()
                        WHERE appointment_id = %s AND status = 'booked'
                        RETURNING technician_id, time_slot;
                        """,
                        (appointment_id,),
                    )

                    # Lock technician roster to serialize concurrent slot allocations
                    cur.execute(
                        "SELECT * FROM technicians WHERE active = TRUE ORDER BY technician_id FOR UPDATE;"
                    )
                    techs = list(cur.fetchall())

                    cur.execute(
                        """
                        SELECT technician_id, time_slot
                        FROM technician_schedules
                        WHERE scheduled_date = %s AND status = 'booked'
                        FOR UPDATE;
                        """,
                        (target_date,),
                    )
                    booked = list(cur.fetchall())

                    used_by_tech: dict[str, set[str]] = {t["technician_id"]: set() for t in techs}
                    for row in booked:
                        used_by_tech.setdefault(row["technician_id"], set()).add(row["time_slot"])

                    candidates: list[dict[str, Any]] = []
                    for tech in techs:
                        tid = tech["technician_id"]
                        if preferred_technician_id and tid != preferred_technician_id:
                            continue
                        used = used_by_tech.get(tid, set())
                        if len(used) >= tech["max_daily_capacity"] or requested_slot in used:
                            continue
                        specs = tech.get("specialties") or []
                        spec_score = 0 if (not appliance_type or appliance_type in specs) else 1
                        candidates.append({**tech, "spec_score": spec_score, "load": len(used)})

                    candidates.sort(key=lambda t: (t["spec_score"], t["load"], t["technician_id"]))

                    if not candidates:
                        # Compute alternatives before returning conflict
                        alt_slots: list[str] = []
                        for slot in STANDARD_TIME_SLOTS:
                            if slot == requested_slot:
                                continue
                            for tech in techs:
                                used = used_by_tech.get(tech["technician_id"], set())
                                if len(used) < tech["max_daily_capacity"] and slot not in used:
                                    alt_slots.append(slot)
                                    break
                        return {
                            "booked": False,
                            "alternative_slots": alt_slots,
                            "reason": f"All technicians are already booked for {requested_slot}.",
                        }

                    chosen = candidates[0]
                    chosen_tid = chosen["technician_id"]
                    assign_reason = reason or (
                        f"Appointment {decision_status} and technician {chosen_tid} ({chosen['name']}) assigned for {requested_slot}."
                    )

                    try:
                        cur.execute(
                            """
                            INSERT INTO technician_schedules (
                                technician_id, appointment_id, customer_id,
                                scheduled_date, time_slot, status, assigned_reason
                            ) VALUES (%s, %s, %s, %s, %s, 'booked', %s)
                            RETURNING *;
                            """,
                            (
                                chosen_tid,
                                appointment_id,
                                customer_id,
                                target_date,
                                requested_slot,
                                assign_reason,
                            ),
                        )
                    except psycopg.errors.UniqueViolation:
                        return {
                            "booked": False,
                            "alternative_slots": [],
                            "reason": f"Database constraint prevented double-booking {chosen_tid} at {requested_slot}.",
                        }

                    cur.execute(
                        """
                        UPDATE appointments
                        SET status = %s,
                            confirmed_time_slot = %s,
                            preferred_time_slot = %s,
                            assigned_technician_id = %s,
                            notes = %s,
                            updated_at = NOW()
                        WHERE appointment_id = %s;
                        """,
                        (
                            decision_status,
                            requested_slot,
                            requested_slot,
                            chosen_tid,
                            assign_reason,
                            appointment_id,
                        ),
                    )

                    return {
                        "booked": True,
                        "technician_id": chosen_tid,
                        "technician_name": chosen["name"],
                        "time_slot": requested_slot,
                        "reason": assign_reason,
                    }

    def cancel_and_promote_waitlist_tx(
        self,
        appointment_id: str,
        reason: str = "Customer cancelled appointment.",
        sched_date: date | None = None,
    ) -> dict[str, Any]:
        """Cancel appointment, release any locked slot, and promote an eligible waiting-list customer."""
        target_date = sched_date or tomorrow_date()
        promotions: list[dict[str, Any]] = []

        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE technician_schedules
                        SET status = 'released', updated_at = NOW()
                        WHERE appointment_id = %s AND status = 'booked'
                        RETURNING technician_id, time_slot;
                        """,
                        (appointment_id,),
                    )
                    released_slots = list(cur.fetchall())

                    cur.execute(
                        """
                        UPDATE appointments
                        SET status = 'cancelled',
                            assigned_technician_id = NULL,
                            confirmed_time_slot = NULL,
                            notes = %s,
                            updated_at = NOW()
                        WHERE appointment_id = %s
                        RETURNING *;
                        """,
                        (reason, appointment_id),
                    )
                    cancelled_appt = cur.fetchone()

                    if released_slots:
                        cur.execute(
                            "SELECT * FROM technicians WHERE active = TRUE ORDER BY technician_id FOR UPDATE;"
                        )
                        techs = {t["technician_id"]: t for t in cur.fetchall()}

                        cur.execute(
                            """
                            SELECT technician_id, time_slot
                            FROM technician_schedules
                            WHERE scheduled_date = %s AND status = 'booked'
                            FOR UPDATE;
                            """,
                            (target_date,),
                        )
                        used_by_tech: dict[str, set[str]] = {tid: set() for tid in techs}
                        for row in cur.fetchall():
                            used_by_tech.setdefault(row["technician_id"], set()).add(row["time_slot"])

                        cur.execute(
                            """
                            SELECT w.*, c.name AS customer_name
                            FROM waiting_list w
                            JOIN customers c ON c.customer_id = w.customer_id
                            WHERE w.status = 'waiting' AND c.dnd_opt_out = FALSE
                            ORDER BY w.priority ASC, w.created_at ASC
                            FOR UPDATE;
                            """
                        )
                        waiting_rows = list(cur.fetchall())

                        for rel in released_slots:
                            freed_tid = rel["technician_id"]
                            freed_slot = rel["time_slot"]
                            tech = techs.get(freed_tid)
                            if not tech:
                                continue
                            used = used_by_tech.get(freed_tid, set())
                            if freed_slot in used or len(used) >= tech["max_daily_capacity"]:
                                continue
                            specs = tech.get("specialties") or []

                            # Prefer waiting customer matching freed slot & technician specialty
                            matched_wl = None
                            for wl in waiting_rows:
                                if (
                                    wl["preferred_time_slot"] == freed_slot
                                    and wl["appliance_type"] in specs
                                ):
                                    matched_wl = wl
                                    break
                            if not matched_wl:
                                for wl in waiting_rows:
                                    if wl["appliance_type"] in specs:
                                        matched_wl = wl
                                        break
                            if not matched_wl and waiting_rows:
                                matched_wl = waiting_rows[0]

                            if matched_wl:
                                new_appt_id = f"A-{matched_wl['waiting_id']}"
                                promo_reason = (
                                    f"Promoted waiting-list customer {matched_wl['customer_id']} ({matched_wl['waiting_id']}) "
                                    f"into freed {freed_tid} slot {freed_slot}."
                                )
                                cur.execute(
                                    """
                                    INSERT INTO appointments (
                                        appointment_id, customer_id, appliance_type, problem_description,
                                        scheduled_date, preferred_time_slot, confirmed_time_slot,
                                        assigned_technician_id, status, urgency, notes
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'assigned', 'normal', %s)
                                    ON CONFLICT (appointment_id) DO UPDATE SET
                                        status = 'assigned',
                                        confirmed_time_slot = EXCLUDED.confirmed_time_slot,
                                        assigned_technician_id = EXCLUDED.assigned_technician_id,
                                        notes = EXCLUDED.notes,
                                        updated_at = NOW();
                                    """,
                                    (
                                        new_appt_id,
                                        matched_wl["customer_id"],
                                        matched_wl["appliance_type"],
                                        matched_wl["problem_description"],
                                        target_date,
                                        matched_wl["preferred_time_slot"],
                                        freed_slot,
                                        freed_tid,
                                        promo_reason,
                                    ),
                                )
                                cur.execute(
                                    """
                                    INSERT INTO technician_schedules (
                                        technician_id, appointment_id, customer_id,
                                        scheduled_date, time_slot, status, assigned_reason
                                    ) VALUES (%s, %s, %s, %s, %s, 'booked', %s);
                                    """,
                                    (
                                        freed_tid,
                                        new_appt_id,
                                        matched_wl["customer_id"],
                                        target_date,
                                        freed_slot,
                                        promo_reason,
                                    ),
                                )
                                cur.execute(
                                    """
                                    UPDATE waiting_list
                                    SET status = 'promoted',
                                        appointment_id = %s,
                                        promoted_technician_id = %s,
                                        promoted_time_slot = %s,
                                        updated_at = NOW()
                                    WHERE waiting_id = %s;
                                    """,
                                    (new_appt_id, freed_tid, freed_slot, matched_wl["waiting_id"]),
                                )
                                used_by_tech[freed_tid].add(freed_slot)
                                waiting_rows = [w for w in waiting_rows if w["waiting_id"] != matched_wl["waiting_id"]]
                                promotions.append(
                                    {
                                        "waiting_id": matched_wl["waiting_id"],
                                        "customer_id": matched_wl["customer_id"],
                                        "customer_name": matched_wl["customer_name"],
                                        "appointment_id": new_appt_id,
                                        "technician_id": freed_tid,
                                        "time_slot": freed_slot,
                                        "reason": promo_reason,
                                    }
                                )

        return {
            "cancelled_appointment": cancelled_appt,
            "released_slots": released_slots,
            "waitlist_promotions": promotions,
        }

    def enroll_waiting_list_tx(
        self,
        customer_id: str,
        appointment_id: str,
        appliance_type: str,
        problem_description: str,
        preferred_time_slot: str,
    ) -> dict[str, Any]:
        """Place a customer onto the waiting list when desired slots are full."""
        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT * FROM waiting_list WHERE customer_id = %s AND status = 'waiting';",
                        (customer_id,),
                    )
                    existing = cur.fetchone()
                    if existing:
                        return existing

                    cur.execute("SELECT COALESCE(MAX(priority), 0) + 1 AS next_prio FROM waiting_list;")
                    next_prio = cur.fetchone()["next_prio"]
                    waiting_id = f"W{next_prio:03d}"

                    cur.execute(
                        """
                        INSERT INTO waiting_list (
                            waiting_id, customer_id, appointment_id, appliance_type,
                            problem_description, preferred_time_slot, priority, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'waiting')
                        RETURNING *;
                        """,
                        (
                            waiting_id,
                            customer_id,
                            appointment_id,
                            appliance_type or "Appliance",
                            problem_description or "Requested full slot; added to priority waiting list.",
                            preferred_time_slot or "10:00-12:00",
                            next_prio,
                        ),
                    )
                    wl_row = cur.fetchone()
                    cur.execute(
                        """
                        UPDATE appointments
                        SET status = 'waiting_list',
                            preferred_time_slot = COALESCE(%s, preferred_time_slot),
                            notes = %s,
                            updated_at = NOW()
                        WHERE appointment_id = %s;
                        """,
                        (
                            preferred_time_slot,
                            f"Requested slot {preferred_time_slot} full; enrolled on waiting list ({waiting_id}).",
                            appointment_id,
                        ),
                    )
                    return wl_row  # type: ignore[return-value]

    def promote_specific_waitlist_tx(
        self,
        waiting_id: str,
        preferred_time_slot: str | None = None,
        preferred_technician_id: str | None = None,
        sched_date: date | None = None,
    ) -> dict[str, Any]:
        target_date = sched_date or tomorrow_date()
        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT w.*, c.name AS customer_name, c.dnd_opt_out
                        FROM waiting_list w
                        JOIN customers c ON c.customer_id = w.customer_id
                        WHERE w.waiting_id = %s
                        FOR UPDATE;
                        """,
                        (waiting_id,),
                    )
                    wl = cur.fetchone()
                    if not wl:
                        return {"promoted": False, "reason": f"Waiting list entry {waiting_id} not found."}
                    if wl["status"] != "waiting":
                        return {"promoted": False, "reason": f"Waiting list entry {waiting_id} is already {wl['status']}."}
                    if wl["dnd_opt_out"]:
                        return {"promoted": False, "reason": f"Customer {wl['customer_id']} has DND opt-out enabled."}

                    slot = preferred_time_slot or wl["preferred_time_slot"]
                    new_appt_id = wl.get("appointment_id") or f"A-{wl['waiting_id']}"

                    cur.execute(
                        """
                        INSERT INTO appointments (
                            appointment_id, customer_id, appliance_type, problem_description,
                            scheduled_date, preferred_time_slot, status, urgency, notes
                        ) VALUES (%s, %s, %s, %s, %s, %s, 'confirmed', 'normal', %s)
                        ON CONFLICT (appointment_id) DO NOTHING;
                        """,
                        (
                            new_appt_id,
                            wl["customer_id"],
                            wl["appliance_type"],
                            wl["problem_description"],
                            target_date,
                            slot,
                            f"Waitlist entry {waiting_id} queued for slot assignment.",
                        ),
                    )

        booking = self.book_technician_slot_tx(
            appointment_id=new_appt_id,
            customer_id=wl["customer_id"],
            appliance_type=wl["appliance_type"],
            requested_slot=slot,
            decision_status="assigned",
            preferred_technician_id=preferred_technician_id,
            reason=f"Promoted waiting-list entry {waiting_id} and assigned slot {slot}.",
            sched_date=target_date,
        )
        if not booking["booked"]:
            return {"promoted": False, **booking}

        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                        UPDATE waiting_list
                        SET status = 'promoted',
                            appointment_id = %s,
                            promoted_technician_id = %s,
                            promoted_time_slot = %s,
                            updated_at = NOW()
                        WHERE waiting_id = %s;
                        """,
                (new_appt_id, booking["technician_id"], booking["time_slot"], waiting_id),
            )

        return {
            "promoted": True,
            "waiting_id": waiting_id,
            "customer_id": wl["customer_id"],
            "appointment_id": new_appt_id,
            **booking,
        }

    def list_waiting_list(self) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT w.*, c.name AS customer_name, c.phone AS customer_phone,
                           c.address_landmark, c.preferred_language
                    FROM waiting_list w
                    JOIN customers c ON c.customer_id = w.customer_id
                    ORDER BY w.priority ASC, w.created_at ASC;
                    """
            )
            return list(cur.fetchall())

    def create_human_handoff(
        self,
        customer_id: str,
        appointment_id: str | None,
        reason_category: str,
        urgency: str,
        decision_reason: str,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        handoff_id = (
            f"HH-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}-{customer_id}-{uuid.uuid4().hex[:6].upper()}"
        )
        with self.get_pool().connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO human_handoffs (
                            handoff_id, customer_id, appointment_id, reason_category,
                            urgency, decision_reason, review_status, trace_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, 'pending', %s)
                        RETURNING *;
                        """,
                        (
                            handoff_id,
                            customer_id,
                            appointment_id,
                            reason_category,
                            urgency,
                            decision_reason,
                            trace_id,
                        ),
                    )
                    row = cur.fetchone()
                    if appointment_id:
                        cur.execute(
                            """
                            UPDATE appointments
                            SET status = CASE WHEN status = 'do_not_call' THEN status ELSE 'human_handoff' END,
                                urgency = %s,
                                notes = %s,
                                updated_at = NOW()
                            WHERE appointment_id = %s;
                            """,
                            (urgency, decision_reason, appointment_id),
                        )
                    return row  # type: ignore[return-value]

    def list_human_handoffs(self) -> list[dict[str, Any]]:
        with self.get_pool().connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT h.*, c.name AS customer_name, c.phone AS customer_phone,
                           c.address_landmark, c.dnd_opt_out,
                           a.appliance_type, a.problem_description, a.preferred_time_slot
                    FROM human_handoffs h
                    JOIN customers c ON c.customer_id = h.customer_id
                    LEFT JOIN appointments a ON a.appointment_id = h.appointment_id
                    ORDER BY
                        CASE h.urgency WHEN 'urgent' THEN 1 WHEN 'high' THEN 2 ELSE 3 END,
                        h.created_at DESC;
                    """
            )
            return list(cur.fetchall())

    def update_human_handoff(
        self, handoff_id: str, review_status: str, resolution_notes: str | None = None
    ) -> dict[str, Any] | None:
        with self.get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                        UPDATE human_handoffs
                        SET review_status = %s,
                            resolution_notes = COALESCE(%s, resolution_notes),
                            updated_at = NOW()
                        WHERE handoff_id = %s
                        RETURNING *;
                        """,
                (review_status, resolution_notes, handoff_id),
            )
            return cur.fetchone()

    def get_overview_stats(self) -> dict[str, Any]:
        with self.get_pool().connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (
                            WHERE NOT EXISTS (SELECT 1 FROM waiting_list w WHERE w.appointment_id = a.appointment_id)
                        ) AS total_appointments,
                        COUNT(*) FILTER (WHERE a.status IN ('confirmed', 'assigned', 'rescheduled')) AS confirmed_appointments,
                        COUNT(*) FILTER (WHERE a.status = 'assigned') AS assigned_appointments,
                        COUNT(*) FILTER (WHERE a.status = 'rescheduled') AS rescheduled_appointments,
                        COUNT(*) FILTER (WHERE a.status = 'cancelled') AS cancelled_appointments,
                        COUNT(*) FILTER (WHERE a.status = 'no_answer') AS no_answer_cases,
                        COUNT(*) FILTER (WHERE a.status = 'do_not_call') AS dnd_cases,
                        COUNT(*) FILTER (WHERE a.status = 'human_handoff') AS human_handoff_appointments,
                        COUNT(*) FILTER (WHERE a.status IN ('scheduled', 'needs_clarification')) AS pending_appointments,
                        COUNT(*) FILTER (WHERE a.status = 'waiting_list') AS waitlisted_appointments
                    FROM appointments a;
                    """
                )
                appt_stats = dict(cur.fetchone() or {})

                cur.execute("SELECT COUNT(*) AS cnt FROM technicians WHERE active = TRUE;")
                tech_count = (cur.fetchone() or {}).get("cnt", 0)

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE status = 'waiting') AS waiting_count,
                        COUNT(*) FILTER (WHERE status = 'promoted') AS promoted_count,
                        COUNT(*) AS total_waiting_list
                    FROM waiting_list;
                    """
                )
                wl_stats = dict(cur.fetchone() or {})

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE review_status IN ('pending', 'in_review')) AS open_handoffs,
                        COUNT(*) AS total_handoffs
                    FROM human_handoffs;
                    """
                )
                hh_stats = dict(cur.fetchone() or {})

                cur.execute(
                    """
                    SELECT t.technician_id, t.name, t.max_daily_capacity,
                           COUNT(ts.id) FILTER (WHERE ts.status = 'booked') AS booked_slots
                    FROM technicians t
                    LEFT JOIN technician_schedules ts
                        ON ts.technician_id = t.technician_id AND ts.status = 'booked'
                    GROUP BY t.technician_id, t.name, t.max_daily_capacity
                    ORDER BY t.technician_id;
                    """
                )
                tech_utilization = list(cur.fetchall())

                cur.execute(
                    """
                    SELECT status, COUNT(*) AS count
                    FROM appointments
                    GROUP BY status
                    ORDER BY status;
                    """
                )
                status_breakdown = list(cur.fetchall())

        total = appt_stats.get("total_appointments", 0) or 1
        handled = (
            (appt_stats.get("confirmed_appointments", 0) or 0)
            + (appt_stats.get("cancelled_appointments", 0) or 0)
            + (appt_stats.get("no_answer_cases", 0) or 0)
            + (appt_stats.get("dnd_cases", 0) or 0)
            + (appt_stats.get("human_handoff_appointments", 0) or 0)
        )
        completion_rate = round(min(100.0, (handled / total) * 100), 1)

        return {
            **appt_stats,
            "total_technicians": tech_count,
            "waiting_list_customers": wl_stats.get("waiting_count", 0),
            "waiting_list_total": wl_stats.get("total_waiting_list", 0),
            "waitlist_promoted": wl_stats.get("promoted_count", 0),
            "human_handoffs": hh_stats.get("total_handoffs", 0),
            "open_human_handoffs": hh_stats.get("open_handoffs", 0),
            "completion_rate_pct": completion_rate,
            "handled_count": handled,
            "technician_utilization": tech_utilization,
            "status_breakdown": status_breakdown,
        }
