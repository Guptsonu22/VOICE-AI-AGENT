from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class for all PostgreSQL models."""


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    address_landmark: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_language: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'English'")
    )
    dnd_opt_out: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    dnd_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    appointments: Mapped[list[Appointment]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    waiting_entries: Mapped[list[WaitingListEntry]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    call_responses: Mapped[list[CallResponse]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    human_handoffs: Mapped[list[HumanHandoff]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class Technician(Base):
    __tablename__ = "technicians"
    __table_args__ = (
        CheckConstraint("max_daily_capacity > 0", name="technicians_max_daily_capacity_check"),
    )

    technician_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    specialties: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    service_zone: Mapped[str] = mapped_column(String(100), nullable=False)
    max_daily_capacity: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("5")
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    appointments: Mapped[list[Appointment]] = relationship(back_populates="assigned_technician")
    schedules: Mapped[list[TechnicianSchedule]] = relationship(
        back_populates="technician", cascade="all, delete-orphan"
    )


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled','confirmed','assigned','cancelled','rescheduled',"
            "'waiting_list','human_handoff','no_answer','do_not_call','needs_clarification')",
            name="appointments_status_check",
        ),
        CheckConstraint("urgency IN ('normal','high','urgent')", name="appointments_urgency_check"),
        Index("idx_appointments_customer", "customer_id"),
        Index("idx_appointments_status_date", "status", "scheduled_date"),
    )

    appointment_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=False
    )
    appliance_type: Mapped[str] = mapped_column(String(80), nullable=False)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    preferred_time_slot: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confirmed_time_slot: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assigned_technician_id: Mapped[str | None] = mapped_column(
        String(20), ForeignKey("technicians.technician_id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'scheduled'")
    )
    urgency: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'normal'")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    customer: Mapped[Customer] = relationship(back_populates="appointments")
    assigned_technician: Mapped[Technician | None] = relationship(back_populates="appointments")
    schedules: Mapped[list[TechnicianSchedule]] = relationship(
        back_populates="appointment", cascade="all, delete-orphan"
    )
    call_responses: Mapped[list[CallResponse]] = relationship(
        back_populates="appointment", cascade="all, delete-orphan"
    )


class WaitingListEntry(Base):
    __tablename__ = "waiting_list"
    __table_args__ = (
        CheckConstraint("priority > 0", name="waiting_list_priority_check"),
        CheckConstraint(
            "status IN ('waiting','promoted','cancelled','expired')",
            name="waiting_list_status_check",
        ),
        Index("idx_waiting_list_status_priority", "status", "priority"),
    )

    waiting_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[str | None] = mapped_column(
        String(20), ForeignKey("appointments.appointment_id", ondelete="SET NULL"), nullable=True
    )
    appliance_type: Mapped[str] = mapped_column(String(80), nullable=False)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_time_slot: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'waiting'")
    )
    promoted_technician_id: Mapped[str | None] = mapped_column(
        String(20), ForeignKey("technicians.technician_id", ondelete="SET NULL"), nullable=True
    )
    promoted_time_slot: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    customer: Mapped[Customer] = relationship(back_populates="waiting_entries")


class CallResponse(Base):
    __tablename__ = "call_responses"
    __table_args__ = (
        CheckConstraint(
            "response_type IN ('confirmed','cancelled','rescheduled','wrong_key',"
            "'no_answer','do_not_call','faq_query','detail_update','clarification')",
            name="call_responses_response_type_check",
        ),
        Index("idx_call_responses_customer_created", "customer_id", text("created_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("appointments.appointment_id", ondelete="CASCADE"), nullable=False
    )
    pressed_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    raw_input: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_type: Mapped[str] = mapped_column(String(32), nullable=False)
    call_status: Mapped[str] = mapped_column(String(32), nullable=False)
    agent_message: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'English'")
    )
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    customer: Mapped[Customer] = relationship(back_populates="call_responses")
    appointment: Mapped[Appointment] = relationship(back_populates="call_responses")


class TechnicianSchedule(Base):
    __tablename__ = "technician_schedules"
    __table_args__ = (
        CheckConstraint(
            "status IN ('booked','completed','released')",
            name="technician_schedules_status_check",
        ),
        Index(
            "uq_technician_slot_active",
            "technician_id",
            "scheduled_date",
            "time_slot",
            unique=True,
            postgresql_where=text("status = 'booked'"),
        ),
        Index(
            "uq_appointment_active_slot",
            "appointment_id",
            unique=True,
            postgresql_where=text("status = 'booked'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    technician_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("technicians.technician_id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("appointments.appointment_id", ondelete="CASCADE"), nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=False
    )
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    time_slot: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'booked'")
    )
    assigned_reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    technician: Mapped[Technician] = relationship(back_populates="schedules")
    appointment: Mapped[Appointment] = relationship(back_populates="schedules")


class HumanHandoff(Base):
    __tablename__ = "human_handoffs"
    __table_args__ = (
        CheckConstraint(
            "reason_category IN ('urgent_safety','unclear_details','unknown_faq_pricing',"
            "'dnd_request','slot_conflict','customer_request')",
            name="human_handoffs_reason_category_check",
        ),
        CheckConstraint("urgency IN ('normal','high','urgent')", name="human_handoffs_urgency_check"),
        CheckConstraint(
            "review_status IN ('pending','in_review','resolved','dismissed')",
            name="human_handoffs_review_status_check",
        ),
        Index(
            "idx_human_handoffs_status_urgency",
            "review_status",
            "urgency",
            text("created_at DESC"),
        ),
    )

    handoff_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[str | None] = mapped_column(
        String(20), ForeignKey("appointments.appointment_id", ondelete="SET NULL"), nullable=True
    )
    reason_category: Mapped[str] = mapped_column(String(40), nullable=False)
    urgency: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'normal'")
    )
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'pending'")
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    customer: Mapped[Customer] = relationship(back_populates="human_handoffs")
