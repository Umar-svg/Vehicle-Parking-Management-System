from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import CHAR, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, INNODB_ARGS

UTCDateTime = DATETIME(fsp=6)


class UserRole(str, Enum):
    DRIVER = "driver"
    ATTENDANT = "attendant"
    ADMIN = "admin"


class VehicleType(str, Enum):
    CAR = "car"
    MOTORCYCLE = "motorcycle"


class ReservationStatus(str, Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    CONSUMED = "consumed"


class SessionStatus(str, Enum):
    ACTIVE = "active"
    AWAITING_PAYMENT = "awaiting_payment"
    COMPLETED = "completed"


class PaymentMethod(str, Enum):
    CASH = "cash"
    SIMULATED_DIGITAL = "simulated_digital"
    ZERO_FEE = "zero_fee"


class ClaimType(str, Enum):
    RESERVATION = "reservation"
    SESSION = "session"


class NotificationType(str, Enum):
    RESERVATION_CONFIRMED = "reservation_confirmed"
    RESERVATION_CANCELLED = "reservation_cancelled"
    RESERVATION_EXPIRED = "reservation_expired"
    PARKING_COMPLETED = "parking_completed"


def _enum_values(enum_cls: type[Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class User(Base):
    __tablename__ = "users"
    __table_args__ = (INNODB_ARGS,)

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, values_callable=_enum_values, name="user_role"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user")
    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="owner")
    assigned_areas: Mapped[list["AttendantArea"]] = relationship(back_populates="attendant")


class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (
        Index("ix_user_sessions_user_active", "user_id", "revoked_at"),
        INNODB_ARGS,
    )

    session_token_hash: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    csrf_token: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        Index("ix_vehicles_owner_active", "owner_id", "is_active"),
        INNODB_ARGS,
    )

    vehicle_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    plate_display: Mapped[str] = mapped_column(String(32), nullable=False)
    plate_normalized: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    vehicle_type: Mapped[VehicleType] = mapped_column(
        SAEnum(VehicleType, values_callable=_enum_values, name="vehicle_type"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    owner: Mapped["User | None"] = relationship(back_populates="vehicles")


class ParkingArea(Base):
    __tablename__ = "parking_areas"
    __table_args__ = (INNODB_ARGS,)

    area_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    slots: Mapped[list["ParkingSlot"]] = relationship(back_populates="area")
    rates: Mapped[list["ParkingRate"]] = relationship(back_populates="area")


class ParkingRate(Base):
    __tablename__ = "parking_rates"
    __table_args__ = (
        CheckConstraint("hourly_rate >= 0", name="hourly_rate_nonnegative"),
        Index("ix_parking_rates_area_effective", "area_id", "effective_at", "rate_id"),
        INNODB_ARGS,
    )

    rate_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), nullable=False
    )
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )

    area: Mapped["ParkingArea"] = relationship(back_populates="rates")


class ParkingSlot(Base):
    __tablename__ = "parking_slots"
    __table_args__ = (
        UniqueConstraint("area_id", "slot_number", name="uq_parking_slots_area_number"),
        Index("ix_parking_slots_area_type_active", "area_id", "vehicle_type", "is_active"),
        INNODB_ARGS,
    )

    slot_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), nullable=False
    )
    slot_number: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_type: Mapped[VehicleType] = mapped_column(
        SAEnum(VehicleType, values_callable=_enum_values, name="slot_vehicle_type"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    area: Mapped["ParkingArea"] = relationship(back_populates="slots")


class AttendantArea(Base):
    __tablename__ = "attendant_areas"
    __table_args__ = (INNODB_ARGS,)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), primary_key=True
    )
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    attendant: Mapped["User"] = relationship(back_populates="assigned_areas")
    area: Mapped["ParkingArea"] = relationship()


class Setting(Base):
    __tablename__ = "settings"
    __table_args__ = (INNODB_ARGS,)

    setting_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    setting_value: Mapped[str] = mapped_column(String(255), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        Index("ix_reservations_status_expires", "status", "expires_at"),
        Index("ix_reservations_user_status", "user_id", "status"),
        Index("ix_reservations_area_status", "area_id", "status"),
        INNODB_ARGS,
    )

    reservation_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    reference: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vehicles.vehicle_id", ondelete="RESTRICT"), nullable=False
    )
    slot_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_slots.slot_id", ondelete="RESTRICT"), nullable=False
    )
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), nullable=False
    )
    confirmed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        SAEnum(ReservationStatus, values_callable=_enum_values, name="reservation_status"),
        nullable=False,
    )
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    area_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    area_location_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    slot_number_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_plate_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_type_snapshot: Mapped[VehicleType] = mapped_column(
        SAEnum(VehicleType, values_callable=_enum_values, name="res_vehicle_type"),
        nullable=False,
    )

    user: Mapped["User"] = relationship()
    vehicle: Mapped["Vehicle"] = relationship()
    slot: Mapped["ParkingSlot"] = relationship()
    area: Mapped["ParkingArea"] = relationship()


class ParkingSession(Base):
    __tablename__ = "parking_sessions"
    __table_args__ = (
        Index("ix_parking_sessions_area_status", "area_id", "status"),
        Index("ix_parking_sessions_vehicle_status", "vehicle_id", "status"),
        Index("ix_parking_sessions_entry_time", "entry_time"),
        INNODB_ARGS,
    )

    session_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vehicles.vehicle_id", ondelete="RESTRICT"), nullable=False
    )
    slot_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_slots.slot_id", ondelete="RESTRICT"), nullable=False
    )
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), nullable=False
    )
    rate_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_rates.rate_id", ondelete="RESTRICT"), nullable=False
    )
    reservation_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("reservations.reservation_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    entry_operator_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    exit_operator_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    entry_time: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    checkout_time: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    hourly_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    area_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    area_location_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    slot_number_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_plate_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    vehicle_type_snapshot: Mapped[VehicleType] = mapped_column(
        SAEnum(VehicleType, values_callable=_enum_values, name="sess_vehicle_type"),
        nullable=False,
    )

    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    billed_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fee_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    status: Mapped[SessionStatus] = mapped_column(
        SAEnum(SessionStatus, values_callable=_enum_values, name="session_status"),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship()
    slot: Mapped["ParkingSlot"] = relationship()
    area: Mapped["ParkingArea"] = relationship()
    rate: Mapped["ParkingRate"] = relationship()
    reservation: Mapped["Reservation | None"] = relationship()
    ticket: Mapped["ParkingTicket | None"] = relationship(back_populates="session", uselist=False)
    payment: Mapped["Payment | None"] = relationship(back_populates="session", uselist=False)


class ParkingTicket(Base):
    __tablename__ = "parking_tickets"
    __table_args__ = (INNODB_ARGS,)

    ticket_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("parking_sessions.session_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    reference: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    session: Mapped["ParkingSession"] = relationship(back_populates="ticket")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="payment_amount_nonnegative"),
        Index("ix_payments_paid_at", "paid_at"),
        INNODB_ARGS,
    )

    payment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("parking_sessions.session_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    recorded_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    method: Mapped[PaymentMethod] = mapped_column(
        SAEnum(PaymentMethod, values_callable=_enum_values, name="payment_method"),
        nullable=False,
    )
    local_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    paid_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    session: Mapped["ParkingSession"] = relationship(back_populates="payment")
    operator: Mapped["User"] = relationship()


class LiveClaim(Base):
    __tablename__ = "live_claims"
    __table_args__ = (
        CheckConstraint(
            "(claim_type = 'reservation' AND reservation_id IS NOT NULL AND session_id IS NULL) "
            "OR (claim_type = 'session' AND session_id IS NOT NULL AND reservation_id IS NULL)",
            name="live_claims_exactly_one",
        ),
        Index("ix_live_claims_area", "area_id"),
        INNODB_ARGS,
    )

    claim_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("vehicles.vehicle_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    slot_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("parking_slots.slot_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    area_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parking_areas.area_id", ondelete="RESTRICT"), nullable=False
    )
    claim_type: Mapped[ClaimType] = mapped_column(
        SAEnum(ClaimType, values_callable=_enum_values, name="claim_type"),
        nullable=False,
    )
    reservation_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("reservations.reservation_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    session_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("parking_sessions.session_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_created", "user_id", "created_at"),
        INNODB_ARGS,
    )

    notice_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    event_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    event_type: Mapped[NotificationType] = mapped_column(
        SAEnum(NotificationType, values_callable=_enum_values, name="notification_type"),
        nullable=False,
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped["User"] = relationship()
