"""Initial VPMS schema (14 InnoDB tables with full constraints)

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25 01:20:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INNODB = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.Enum("driver", "attendant", "admin", name="user_role"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.PrimaryKeyConstraint("user_id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        **INNODB,
    )

    op.create_table(
        "user_sessions",
        sa.Column("session_token_hash", mysql.CHAR(length=64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("csrf_token", mysql.CHAR(length=64), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("last_activity_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("expires_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("revoked_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_user_sessions_user_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("session_token_hash", name="pk_user_sessions"),
        **INNODB,
    )
    op.create_index("ix_user_sessions_user_active", "user_sessions", ["user_id", "revoked_at"])

    op.create_table(
        "vehicles",
        sa.Column("vehicle_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=True),
        sa.Column("plate_display", sa.String(length=32), nullable=False),
        sa.Column("plate_normalized", sa.String(length=32), nullable=False),
        sa.Column("vehicle_type", sa.Enum("car", "motorcycle", name="vehicle_type"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.user_id"], name="fk_vehicles_owner_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("vehicle_id", name="pk_vehicles"),
        sa.UniqueConstraint("plate_normalized", name="uq_vehicles_plate_normalized"),
        **INNODB,
    )
    op.create_index("ix_vehicles_owner_active", "vehicles", ["owner_id", "is_active"])

    op.create_table(
        "parking_areas",
        sa.Column("area_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.PrimaryKeyConstraint("area_id", name="pk_parking_areas"),
        sa.UniqueConstraint("name", name="uq_parking_areas_name"),
        **INNODB,
    )

    op.create_table(
        "parking_rates",
        sa.Column("rate_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("hourly_rate", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("effective_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("hourly_rate >= 0", name="ck_parking_rates_hourly_rate_nonnegative"),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_parking_rates_area_id_parking_areas", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.user_id"], name="fk_parking_rates_created_by_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("rate_id", name="pk_parking_rates"),
        **INNODB,
    )
    op.create_index("ix_parking_rates_area_effective", "parking_rates", ["area_id", "effective_at", "rate_id"])

    op.create_table(
        "parking_slots",
        sa.Column("slot_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("slot_number", sa.String(length=32), nullable=False),
        sa.Column("vehicle_type", sa.Enum("car", "motorcycle", name="slot_vehicle_type"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_parking_slots_area_id_parking_areas", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("slot_id", name="pk_parking_slots"),
        sa.UniqueConstraint("area_id", "slot_number", name="uq_parking_slots_area_number"),
        **INNODB,
    )
    op.create_index("ix_parking_slots_area_type_active", "parking_slots", ["area_id", "vehicle_type", "is_active"])

    op.create_table(
        "attendant_areas",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("assigned_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_attendant_areas_area_id_parking_areas", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_attendant_areas_user_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id", "area_id", name="pk_attendant_areas"),
        **INNODB,
    )

    op.create_table(
        "settings",
        sa.Column("setting_key", sa.String(length=64), nullable=False),
        sa.Column("setting_value", sa.String(length=255), nullable=False),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(["updated_by"], ["users.user_id"], name="fk_settings_updated_by_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("setting_key", name="pk_settings"),
        **INNODB,
    )

    op.create_table(
        "reservations",
        sa.Column("reservation_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("reference", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=False),
        sa.Column("slot_id", sa.BigInteger(), nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("confirmed_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("expires_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("status", sa.Enum("confirmed", "cancelled", "expired", "consumed", name="reservation_status"), nullable=False),
        sa.Column("closed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("area_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column("area_location_snapshot", sa.String(length=255), nullable=False),
        sa.Column("slot_number_snapshot", sa.String(length=32), nullable=False),
        sa.Column("vehicle_plate_snapshot", sa.String(length=32), nullable=False),
        sa.Column("vehicle_type_snapshot", sa.Enum("car", "motorcycle", name="res_vehicle_type"), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_reservations_area_id_parking_areas", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["slot_id"], ["parking_slots.slot_id"], name="fk_reservations_slot_id_parking_slots", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_reservations_user_id_users", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.vehicle_id"], name="fk_reservations_vehicle_id_vehicles", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("reservation_id", name="pk_reservations"),
        sa.UniqueConstraint("reference", name="uq_reservations_reference"),
        **INNODB,
    )
    op.create_index("ix_reservations_status_expires", "reservations", ["status", "expires_at"])
    op.create_index("ix_reservations_user_status", "reservations", ["user_id", "status"])
    op.create_index("ix_reservations_area_status", "reservations", ["area_id", "status"])

    op.create_table(
        "parking_sessions",
        sa.Column("session_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=False),
        sa.Column("slot_id", sa.BigInteger(), nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("rate_id", sa.BigInteger(), nullable=False),
        sa.Column("reservation_id", sa.BigInteger(), nullable=True),
        sa.Column("entry_operator_id", sa.BigInteger(), nullable=False),
        sa.Column("exit_operator_id", sa.BigInteger(), nullable=True),
        sa.Column("entry_time", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("checkout_time", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("hourly_rate_snapshot", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("area_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column("area_location_snapshot", sa.String(length=255), nullable=False),
        sa.Column("slot_number_snapshot", sa.String(length=32), nullable=False),
        sa.Column("vehicle_plate_snapshot", sa.String(length=32), nullable=False),
        sa.Column("vehicle_type_snapshot", sa.Enum("car", "motorcycle", name="sess_vehicle_type"), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("billed_hours", sa.Integer(), nullable=True),
        sa.Column("fee_amount", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("status", sa.Enum("active", "awaiting_payment", "completed", name="session_status"), nullable=False),
        sa.Column("completed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_parking_sessions_area_id_parking_areas", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["entry_operator_id"], ["users.user_id"], name="fk_parking_sessions_entry_operator_id_users", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exit_operator_id"], ["users.user_id"], name="fk_parking_sessions_exit_operator_id_users", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["rate_id"], ["parking_rates.rate_id"], name="fk_parking_sessions_rate_id_parking_rates", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reservation_id"], ["reservations.reservation_id"], name="fk_parking_sessions_reservation_id_reservations", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["slot_id"], ["parking_slots.slot_id"], name="fk_parking_sessions_slot_id_parking_slots", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.vehicle_id"], name="fk_parking_sessions_vehicle_id_vehicles", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("session_id", name="pk_parking_sessions"),
        sa.UniqueConstraint("reservation_id", name="uq_parking_sessions_reservation_id"),
        **INNODB,
    )
    op.create_index("ix_parking_sessions_area_status", "parking_sessions", ["area_id", "status"])
    op.create_index("ix_parking_sessions_vehicle_status", "parking_sessions", ["vehicle_id", "status"])
    op.create_index("ix_parking_sessions_entry_time", "parking_sessions", ["entry_time"])

    op.create_table(
        "parking_tickets",
        sa.Column("ticket_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("reference", sa.String(length=32), nullable=False),
        sa.Column("issued_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["parking_sessions.session_id"], name="fk_parking_tickets_session_id_parking_sessions", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("ticket_id", name="pk_parking_tickets"),
        sa.UniqueConstraint("reference", name="uq_parking_tickets_reference"),
        sa.UniqueConstraint("session_id", name="uq_parking_tickets_session_id"),
        **INNODB,
    )

    op.create_table(
        "payments",
        sa.Column("payment_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("recorded_by", sa.BigInteger(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("method", sa.Enum("cash", "simulated_digital", "zero_fee", name="payment_method"), nullable=False),
        sa.Column("local_reference", sa.String(length=64), nullable=True),
        sa.Column("paid_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint("amount >= 0", name="ck_payments_payment_amount_nonnegative"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.user_id"], name="fk_payments_recorded_by_users", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["session_id"], ["parking_sessions.session_id"], name="fk_payments_session_id_parking_sessions", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("payment_id", name="pk_payments"),
        sa.UniqueConstraint("local_reference", name="uq_payments_local_reference"),
        sa.UniqueConstraint("session_id", name="uq_payments_session_id"),
        **INNODB,
    )
    op.create_index("ix_payments_paid_at", "payments", ["paid_at"])

    op.create_table(
        "live_claims",
        sa.Column("claim_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=False),
        sa.Column("slot_id", sa.BigInteger(), nullable=False),
        sa.Column("area_id", sa.BigInteger(), nullable=False),
        sa.Column("claim_type", sa.Enum("reservation", "session", name="claim_type"), nullable=False),
        sa.Column("reservation_id", sa.BigInteger(), nullable=True),
        sa.Column("session_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint(
            "(claim_type = 'reservation' AND reservation_id IS NOT NULL AND session_id IS NULL) "
            "OR (claim_type = 'session' AND session_id IS NOT NULL AND reservation_id IS NULL)",
            name="ck_live_claims_live_claims_exactly_one",
        ),
        sa.ForeignKeyConstraint(["area_id"], ["parking_areas.area_id"], name="fk_live_claims_area_id_parking_areas", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reservation_id"], ["reservations.reservation_id"], name="fk_live_claims_reservation_id_reservations", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["session_id"], ["parking_sessions.session_id"], name="fk_live_claims_session_id_parking_sessions", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["slot_id"], ["parking_slots.slot_id"], name="fk_live_claims_slot_id_parking_slots", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.vehicle_id"], name="fk_live_claims_vehicle_id_vehicles", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("claim_id", name="pk_live_claims"),
        sa.UniqueConstraint("reservation_id", name="uq_live_claims_reservation_id"),
        sa.UniqueConstraint("session_id", name="uq_live_claims_session_id"),
        sa.UniqueConstraint("slot_id", name="uq_live_claims_slot_id"),
        sa.UniqueConstraint("vehicle_id", name="uq_live_claims_vehicle_id"),
        **INNODB,
    )
    op.create_index("ix_live_claims_area", "live_claims", ["area_id"])

    op.create_table(
        "notifications",
        sa.Column("notice_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("event_key", sa.String(length=120), nullable=False),
        sa.Column(
            "event_type",
            sa.Enum(
                "reservation_confirmed",
                "reservation_cancelled",
                "reservation_expired",
                "parking_completed",
                name="notification_type",
            ),
            nullable=False,
        ),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("read_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], name="fk_notifications_user_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("notice_id", name="pk_notifications"),
        sa.UniqueConstraint("event_key", name="uq_notifications_event_key"),
        **INNODB,
    )
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("live_claims")
    op.drop_table("payments")
    op.drop_table("parking_tickets")
    op.drop_table("parking_sessions")
    op.drop_table("reservations")
    op.drop_table("settings")
    op.drop_table("attendant_areas")
    op.drop_table("parking_slots")
    op.drop_table("parking_rates")
    op.drop_table("parking_areas")
    op.drop_table("vehicles")
    op.drop_table("user_sessions")
    op.drop_table("users")
