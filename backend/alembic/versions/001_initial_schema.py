"""Initial PostgreSQL schema for Shramii Voice AI Agent.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("address_landmark", sa.String(length=255), nullable=False),
        sa.Column("preferred_language", sa.String(length=20), server_default=sa.text("'English'"), nullable=False),
        sa.Column("dnd_opt_out", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
        sa.Column("dnd_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("customer_id"),
        sa.UniqueConstraint("phone"),
    )

    op.create_table(
        "technicians",
        sa.Column("technician_id", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("specialties", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("service_zone", sa.String(length=100), nullable=False),
        sa.Column("max_daily_capacity", sa.Integer(), server_default=sa.text("5"), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("TRUE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("max_daily_capacity > 0", name="technicians_max_daily_capacity_check"),
        sa.PrimaryKeyConstraint("technician_id"),
        sa.UniqueConstraint("phone"),
    )

    op.create_table(
        "appointments",
        sa.Column("appointment_id", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("appliance_type", sa.String(length=80), nullable=False),
        sa.Column("problem_description", sa.Text(), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("preferred_time_slot", sa.String(length=32), nullable=True),
        sa.Column("confirmed_time_slot", sa.String(length=32), nullable=True),
        sa.Column("assigned_technician_id", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'scheduled'"), nullable=False),
        sa.Column("urgency", sa.String(length=16), server_default=sa.text("'normal'"), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('scheduled','confirmed','assigned','cancelled','rescheduled','waiting_list','human_handoff','no_answer','do_not_call','needs_clarification')",
            name="appointments_status_check",
        ),
        sa.CheckConstraint("urgency IN ('normal','high','urgent')", name="appointments_urgency_check"),
        sa.ForeignKeyConstraint(["assigned_technician_id"], ["technicians.technician_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("appointment_id"),
    )
    op.create_index("idx_appointments_customer", "appointments", ["customer_id"], unique=False)
    op.create_index("idx_appointments_status_date", "appointments", ["status", "scheduled_date"], unique=False)

    op.create_table(
        "waiting_list",
        sa.Column("waiting_id", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("appointment_id", sa.String(length=20), nullable=True),
        sa.Column("appliance_type", sa.String(length=80), nullable=False),
        sa.Column("problem_description", sa.Text(), nullable=False),
        sa.Column("preferred_time_slot", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'waiting'"), nullable=False),
        sa.Column("promoted_technician_id", sa.String(length=20), nullable=True),
        sa.Column("promoted_time_slot", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("priority > 0", name="waiting_list_priority_check"),
        sa.CheckConstraint("status IN ('waiting','promoted','cancelled','expired')", name="waiting_list_status_check"),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.appointment_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["promoted_technician_id"], ["technicians.technician_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("waiting_id"),
    )
    op.create_index("idx_waiting_list_status_priority", "waiting_list", ["status", "priority"], unique=False)

    op.create_table(
        "call_responses",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("appointment_id", sa.String(length=20), nullable=False),
        sa.Column("pressed_key", sa.String(length=32), nullable=True),
        sa.Column("raw_input", sa.Text(), nullable=True),
        sa.Column("response_type", sa.String(length=32), nullable=False),
        sa.Column("call_status", sa.String(length=32), nullable=False),
        sa.Column("agent_message", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=20), server_default=sa.text("'English'"), nullable=False),
        sa.Column("trace_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "response_type IN ('confirmed','cancelled','rescheduled','wrong_key','no_answer','do_not_call','faq_query','detail_update','clarification')",
            name="call_responses_response_type_check",
        ),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.appointment_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_call_responses_customer_created",
        "call_responses",
        ["customer_id", sa.literal_column("created_at DESC")],
        unique=False,
    )

    op.create_table(
        "technician_schedules",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("technician_id", sa.String(length=20), nullable=False),
        sa.Column("appointment_id", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("time_slot", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), server_default=sa.text("'booked'"), nullable=False),
        sa.Column("assigned_reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('booked','completed','released')", name="technician_schedules_status_check"),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.appointment_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["technician_id"], ["technicians.technician_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_technician_slot_active",
        "technician_schedules",
        ["technician_id", "scheduled_date", "time_slot"],
        unique=True,
        postgresql_where=sa.text("status = 'booked'"),
    )
    op.create_index(
        "uq_appointment_active_slot",
        "technician_schedules",
        ["appointment_id"],
        unique=True,
        postgresql_where=sa.text("status = 'booked'"),
    )

    op.create_table(
        "human_handoffs",
        sa.Column("handoff_id", sa.String(length=32), nullable=False),
        sa.Column("customer_id", sa.String(length=20), nullable=False),
        sa.Column("appointment_id", sa.String(length=20), nullable=True),
        sa.Column("reason_category", sa.String(length=40), nullable=False),
        sa.Column("urgency", sa.String(length=16), server_default=sa.text("'normal'"), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=24), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("trace_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "reason_category IN ('urgent_safety','unclear_details','unknown_faq_pricing','dnd_request','slot_conflict','customer_request')",
            name="human_handoffs_reason_category_check",
        ),
        sa.CheckConstraint("urgency IN ('normal','high','urgent')", name="human_handoffs_urgency_check"),
        sa.CheckConstraint("review_status IN ('pending','in_review','resolved','dismissed')", name="human_handoffs_review_status_check"),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.appointment_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.customer_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("handoff_id"),
    )
    op.create_index(
        "idx_human_handoffs_status_urgency",
        "human_handoffs",
        ["review_status", "urgency", sa.literal_column("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_human_handoffs_status_urgency", table_name="human_handoffs")
    op.drop_table("human_handoffs")
    op.drop_index("uq_appointment_active_slot", table_name="technician_schedules", postgresql_where=sa.text("status = 'booked'"))
    op.drop_index("uq_technician_slot_active", table_name="technician_schedules", postgresql_where=sa.text("status = 'booked'"))
    op.drop_table("technician_schedules")
    op.drop_index("idx_call_responses_customer_created", table_name="call_responses")
    op.drop_table("call_responses")
    op.drop_index("idx_waiting_list_status_priority", table_name="waiting_list")
    op.drop_table("waiting_list")
    op.drop_index("idx_appointments_status_date", table_name="appointments")
    op.drop_index("idx_appointments_customer", table_name="appointments")
    op.drop_table("appointments")
    op.drop_table("technicians")
    op.drop_table("customers")
