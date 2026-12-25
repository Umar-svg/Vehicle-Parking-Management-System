from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_attendant_assigned_area_ids
from app.clock import to_utc_iso, utcnow
from app.models.entities import (
    AttendantArea,
    ClaimType,
    LiveClaim,
    ParkingArea,
    ParkingRate,
    ParkingSlot,
    Reservation,
    ReservationStatus,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.schemas.auth import AssignedAreaBrief
from app.schemas.inventory import (
    AdminUserOut,
    AreaOut,
    AreaSlotsResponse,
    SlotCountsOut,
    SlotOut,
    VehicleOut,
)
from app.security import hash_password, normalize_plate
from app.services.auth_service import revoke_all_user_sessions
from app.services.expiry_service import expire_due_reservations


def get_current_rate_row(db: Session, area_id: int) -> ParkingRate:
    rate = db.scalar(
        select(ParkingRate)
        .where(ParkingRate.area_id == area_id)
        .order_by(ParkingRate.effective_at.desc(), ParkingRate.rate_id.desc())
        .limit(1)
    )
    if rate is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Parking area is missing a configured hourly rate.",
        )
    return rate


def _validate_and_normalize_plate(raw_plate: str) -> tuple[str, str]:
    display = raw_plate.strip().upper()
    norm = normalize_plate(raw_plate)
    if len(norm) < 2 or len(norm) > 32:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Registration plate must contain between 2 and 32 alphanumeric characters.",
        )
    return display, norm


def _serialize_vehicle(vehicle: Vehicle, claimed_vehicle_ids: set[int]) -> VehicleOut:
    return VehicleOut(
        vehicle_id=vehicle.vehicle_id,
        owner_id=vehicle.owner_id,
        plate_display=vehicle.plate_display,
        plate_normalized=vehicle.plate_normalized,
        vehicle_type=vehicle.vehicle_type,
        is_active=vehicle.is_active,
        has_live_claim=vehicle.vehicle_id in claimed_vehicle_ids,
        created_at=to_utc_iso(vehicle.created_at) or "",
    )


def list_driver_vehicles(db: Session, driver: User) -> list[VehicleOut]:
    expire_due_reservations(db)
    vehicles = db.scalars(
        select(Vehicle)
        .where(Vehicle.owner_id == driver.user_id)
        .order_by(Vehicle.is_active.desc(), Vehicle.created_at.desc())
    ).all()
    if not vehicles:
        return []
    vids = [v.vehicle_id for v in vehicles]
    claimed_ids = set(
        db.scalars(select(LiveClaim.vehicle_id).where(LiveClaim.vehicle_id.in_(vids))).all()
    )
    return [_serialize_vehicle(v, claimed_ids) for v in vehicles]


def register_vehicle(
    db: Session,
    *,
    owner_id: int | None,
    plate_display: str,
    vehicle_type: VehicleType,
) -> VehicleOut:
    display, norm = _validate_and_normalize_plate(plate_display)
    existing = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == norm))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A vehicle with registration plate '{norm}' is already registered.",
        )

    now = utcnow()
    vehicle = Vehicle(
        owner_id=owner_id,
        plate_display=display,
        plate_normalized=norm,
        vehicle_type=vehicle_type,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(vehicle)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A vehicle with registration plate '{norm}' is already registered.",
        )
    db.refresh(vehicle)
    return _serialize_vehicle(vehicle, set())


def update_driver_vehicle(
    db: Session,
    driver: User,
    vehicle_id: int,
    *,
    plate_display: str | None,
    vehicle_type: VehicleType,
) -> VehicleOut:
    expire_due_reservations(db, commit=False)
    vehicle = db.scalar(
        select(Vehicle).where(Vehicle.vehicle_id == vehicle_id).with_for_update()
    )
    if vehicle is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if vehicle.owner_id != driver.user_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own vehicles.",
        )

    claim = db.scalar(select(LiveClaim).where(LiveClaim.vehicle_id == vehicle.vehicle_id))
    if claim is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vehicle cannot be modified while it has a live reservation or parking session.",
        )

    if plate_display is not None:
        display, norm = _validate_and_normalize_plate(plate_display)
        if norm != vehicle.plate_normalized:
            dup = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == norm))
            if dup is not None:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"A vehicle with registration plate '{norm}' already exists.",
                )
            vehicle.plate_normalized = norm
        vehicle.plate_display = display

    vehicle.vehicle_type = vehicle_type
    vehicle.updated_at = utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A vehicle with that registration plate already exists.",
        )
    db.refresh(vehicle)
    return _serialize_vehicle(vehicle, set())


def set_driver_vehicle_status(
    db: Session, driver: User, vehicle_id: int, *, is_active: bool
) -> VehicleOut:
    expire_due_reservations(db, commit=False)
    vehicle = db.scalar(
        select(Vehicle).where(Vehicle.vehicle_id == vehicle_id).with_for_update()
    )
    if vehicle is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if vehicle.owner_id != driver.user_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage your own vehicles.",
        )

    if not is_active:
        claim = db.scalar(select(LiveClaim).where(LiveClaim.vehicle_id == vehicle.vehicle_id))
        if claim is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vehicle cannot be deactivated while it has a live reservation or parking session.",
            )

    vehicle.is_active = is_active
    vehicle.updated_at = utcnow()
    db.commit()
    db.refresh(vehicle)
    return _serialize_vehicle(vehicle, set())


def _build_area_out(
    area: ParkingArea,
    rate: Decimal,
    slots: list[ParkingSlot],
    claims_by_slot: dict[int, LiveClaim],
) -> AreaOut:
    available = 0
    reserved = 0
    occupied = 0
    inactive = 0
    available_car = 0
    available_moto = 0

    for slot in slots:
        if not area.is_active or not slot.is_active:
            inactive += 1
            continue
        claim = claims_by_slot.get(slot.slot_id)
        if claim is None:
            available += 1
            if slot.vehicle_type == VehicleType.CAR:
                available_car += 1
            else:
                available_moto += 1
        elif claim.claim_type == ClaimType.RESERVATION:
            reserved += 1
        else:
            occupied += 1

    return AreaOut(
        area_id=area.area_id,
        name=area.name,
        location=area.location,
        is_active=area.is_active,
        current_hourly_rate=rate,
        counts=SlotCountsOut(
            total=len(slots),
            available=available,
            reserved=reserved,
            occupied=occupied,
            inactive=inactive,
            available_car=available_car,
            available_motorcycle=available_moto,
        ),
        created_at=to_utc_iso(area.created_at) or "",
    )


def list_areas_for_user(
    db: Session,
    user: User,
    *,
    q: str | None = None,
    vehicle_type: VehicleType | None = None,
) -> list[AreaOut]:
    expire_due_reservations(db)
    stmt = select(ParkingArea)

    if user.role == UserRole.DRIVER:
        stmt = stmt.where(ParkingArea.is_active.is_(True))
    elif user.role == UserRole.ATTENDANT:
        assigned_ids = get_attendant_assigned_area_ids(db, user.user_id)
        if not assigned_ids:
            return []
        stmt = stmt.where(ParkingArea.area_id.in_(assigned_ids))

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                ParkingArea.name.ilike(pattern),
                ParkingArea.location.ilike(pattern),
            )
        )

    areas = db.scalars(stmt.order_by(ParkingArea.name.asc())).all()
    if not areas:
        return []

    area_ids = [a.area_id for a in areas]
    all_slots = db.scalars(
        select(ParkingSlot)
        .where(ParkingSlot.area_id.in_(area_ids))
        .order_by(ParkingSlot.slot_number.asc())
    ).all()
    all_claims = db.scalars(
        select(LiveClaim).where(LiveClaim.area_id.in_(area_ids))
    ).all()

    slots_by_area: dict[int, list[ParkingSlot]] = {aid: [] for aid in area_ids}
    for s in all_slots:
        slots_by_area[s.area_id].append(s)

    claims_by_slot: dict[int, LiveClaim] = {c.slot_id: c for c in all_claims}

    # Fetch latest rate per area
    rates_by_area: dict[int, Decimal] = {}
    all_rates = db.scalars(
        select(ParkingRate)
        .where(ParkingRate.area_id.in_(area_ids))
        .order_by(ParkingRate.effective_at.desc(), ParkingRate.rate_id.desc())
    ).all()
    for r in all_rates:
        if r.area_id not in rates_by_area:
            rates_by_area[r.area_id] = r.hourly_rate

    results: list[AreaOut] = []
    for area in areas:
        area_slots = slots_by_area[area.area_id]
        if vehicle_type is not None:
            has_matching_type = any(
                s.vehicle_type == vehicle_type and s.is_active and area.is_active
                for s in area_slots
            )
            if not has_matching_type:
                continue
        results.append(
            _build_area_out(
                area,
                rates_by_area.get(area.area_id, Decimal("0.00")),
                area_slots,
                claims_by_slot,
            )
        )
    return results


def get_area_slots_for_user(
    db: Session,
    user: User,
    area_id: int,
    *,
    vehicle_type: VehicleType | None = None,
) -> AreaSlotsResponse:
    expire_due_reservations(db)
    area = db.get(ParkingArea, area_id)
    if area is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    if user.role == UserRole.DRIVER and not area.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Parking area is not available."
        )
    if user.role == UserRole.ATTENDANT:
        assigned_ids = get_attendant_assigned_area_ids(db, user.user_id)
        if area_id not in assigned_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this parking area.",
            )

    all_slots = db.scalars(
        select(ParkingSlot)
        .where(ParkingSlot.area_id == area_id)
        .order_by(ParkingSlot.slot_number.asc())
    ).all()
    claims = db.scalars(select(LiveClaim).where(LiveClaim.area_id == area_id)).all()
    claims_by_slot = {c.slot_id: c for c in claims}

    # Fetch vehicles for claims so attendant/admin (or owner driver) can see plate
    claim_vehicle_ids = [c.vehicle_id for c in claims]
    vehicles_by_id: dict[int, Vehicle] = {}
    if claim_vehicle_ids:
        for v in db.scalars(select(Vehicle).where(Vehicle.vehicle_id.in_(claim_vehicle_ids))).all():
            vehicles_by_id[v.vehicle_id] = v

    rate_row = get_current_rate_row(db, area_id)
    area_out = _build_area_out(area, rate_row.hourly_rate, all_slots, claims_by_slot)

    slot_outs: list[SlotOut] = []
    for slot in all_slots:
        if vehicle_type is not None and slot.vehicle_type != vehicle_type:
            continue
        claim = claims_by_slot.get(slot.slot_id)
        if not area.is_active or not slot.is_active:
            eff_status = "inactive"
        elif claim is None:
            eff_status = "available"
        elif claim.claim_type == ClaimType.RESERVATION:
            eff_status = "reserved"
        else:
            eff_status = "occupied"

        show_details = False
        claimed_plate: str | None = None
        if claim is not None:
            v = vehicles_by_id.get(claim.vehicle_id)
            if user.role in (UserRole.ADMIN, UserRole.ATTENDANT):
                show_details = True
            elif user.role == UserRole.DRIVER and v is not None and v.owner_id == user.user_id:
                show_details = True
            if show_details and v is not None:
                claimed_plate = v.plate_normalized

        slot_outs.append(
            SlotOut(
                slot_id=slot.slot_id,
                area_id=slot.area_id,
                slot_number=slot.slot_number,
                vehicle_type=slot.vehicle_type,
                is_active=slot.is_active,
                status=eff_status,
                claim_type=claim.claim_type.value if (claim and show_details) else None,
                reservation_id=claim.reservation_id if (claim and show_details) else None,
                session_id=claim.session_id if (claim and show_details) else None,
                claimed_plate=claimed_plate,
            )
        )

    return AreaSlotsResponse(
        area=area_out,
        slots=slot_outs,
        server_time_utc=to_utc_iso(utcnow()) or "",
    )


def create_area(
    db: Session,
    admin: User,
    *,
    name: str,
    location: str,
    hourly_rate: Decimal,
) -> AreaOut:
    existing = db.scalar(select(ParkingArea).where(ParkingArea.name == name.strip()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A parking area with this name already exists.",
        )
    now = utcnow()
    area = ParkingArea(
        name=name.strip(),
        location=location.strip(),
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(area)
    try:
        db.flush()
        rate = ParkingRate(
            area_id=area.area_id,
            hourly_rate=hourly_rate.quantize(Decimal("0.01")),
            effective_at=now,
            created_by=admin.user_id,
        )
        db.add(rate)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A parking area with this name already exists.",
        )
    db.refresh(area)
    return _build_area_out(area, rate.hourly_rate, [], {})


def update_area(db: Session, area_id: int, *, name: str, location: str) -> AreaOut:
    area = db.scalar(
        select(ParkingArea).where(ParkingArea.area_id == area_id).with_for_update()
    )
    if area is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    clean_name = name.strip()
    if clean_name != area.name:
        dup = db.scalar(select(ParkingArea).where(ParkingArea.name == clean_name))
        if dup is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another parking area already uses this name.",
            )

    area.name = clean_name
    area.location = location.strip()
    area.updated_at = utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another parking area already uses this name.",
        )

    rate = get_current_rate_row(db, area.area_id)
    slots = db.scalars(select(ParkingSlot).where(ParkingSlot.area_id == area.area_id)).all()
    claims = {
        c.slot_id: c
        for c in db.scalars(select(LiveClaim).where(LiveClaim.area_id == area.area_id)).all()
    }
    return _build_area_out(area, rate.hourly_rate, slots, claims)


def set_area_status(db: Session, area_id: int, *, is_active: bool) -> AreaOut:
    # Consistent lock ordering: parking_areas first
    area = db.scalar(
        select(ParkingArea).where(ParkingArea.area_id == area_id).with_for_update()
    )
    if area is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    expire_due_reservations(db, commit=False)

    if not is_active:
        live_count = db.scalar(
            select(func.count(LiveClaim.claim_id)).where(LiveClaim.area_id == area_id)
        )
        if live_count and live_count > 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate parking area while live reservations or parking sessions exist.",
            )

    area.is_active = is_active
    area.updated_at = utcnow()
    db.commit()

    rate = get_current_rate_row(db, area.area_id)
    slots = db.scalars(select(ParkingSlot).where(ParkingSlot.area_id == area.area_id)).all()
    claims = {
        c.slot_id: c
        for c in db.scalars(select(LiveClaim).where(LiveClaim.area_id == area.area_id)).all()
    }
    return _build_area_out(area, rate.hourly_rate, slots, claims)


def set_area_rate(db: Session, admin: User, area_id: int, *, hourly_rate: Decimal) -> AreaOut:
    area = db.get(ParkingArea, area_id)
    if area is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    now = utcnow()
    rate = ParkingRate(
        area_id=area_id,
        hourly_rate=hourly_rate.quantize(Decimal("0.01")),
        effective_at=now,
        created_by=admin.user_id,
    )
    db.add(rate)
    db.commit()

    slots = db.scalars(select(ParkingSlot).where(ParkingSlot.area_id == area.area_id)).all()
    claims = {
        c.slot_id: c
        for c in db.scalars(select(LiveClaim).where(LiveClaim.area_id == area.area_id)).all()
    }
    return _build_area_out(area, rate.hourly_rate, slots, claims)


def create_slot(
    db: Session, area_id: int, *, slot_number: str, vehicle_type: VehicleType
) -> SlotOut:
    area = db.get(ParkingArea, area_id)
    if area is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    clean_num = slot_number.strip().upper()
    existing = db.scalar(
        select(ParkingSlot).where(
            ParkingSlot.area_id == area_id,
            ParkingSlot.slot_number == clean_num,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot '{clean_num}' already exists in this parking area.",
        )

    now = utcnow()
    slot = ParkingSlot(
        area_id=area_id,
        slot_number=clean_num,
        vehicle_type=vehicle_type,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(slot)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot '{clean_num}' already exists in this parking area.",
        )
    db.refresh(slot)
    return SlotOut(
        slot_id=slot.slot_id,
        area_id=slot.area_id,
        slot_number=slot.slot_number,
        vehicle_type=slot.vehicle_type,
        is_active=slot.is_active,
        status="available" if area.is_active else "inactive",
    )


def update_slot(
    db: Session, slot_id: int, *, slot_number: str, vehicle_type: VehicleType
) -> SlotOut:
    slot_lookup = db.get(ParkingSlot, slot_id)
    if slot_lookup is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")

    # Lock area then slot
    area = db.scalar(
        select(ParkingArea)
        .where(ParkingArea.area_id == slot_lookup.area_id)
        .with_for_update()
    )
    slot = db.scalar(
        select(ParkingSlot).where(ParkingSlot.slot_id == slot_id).with_for_update()
    )
    assert area is not None and slot is not None

    expire_due_reservations(db, commit=False)
    claim = db.scalar(select(LiveClaim).where(LiveClaim.slot_id == slot.slot_id))
    if claim is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only available or inactive slots can be edited.",
        )

    clean_num = slot_number.strip().upper()
    if clean_num != slot.slot_number:
        dup = db.scalar(
            select(ParkingSlot).where(
                ParkingSlot.area_id == slot.area_id,
                ParkingSlot.slot_number == clean_num,
            )
        )
        if dup is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slot '{clean_num}' already exists in this parking area.",
            )

    slot.slot_number = clean_num
    slot.vehicle_type = vehicle_type
    slot.updated_at = utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot '{clean_num}' already exists in this parking area.",
        )
    db.refresh(slot)
    eff = "available" if (area.is_active and slot.is_active) else "inactive"
    return SlotOut(
        slot_id=slot.slot_id,
        area_id=slot.area_id,
        slot_number=slot.slot_number,
        vehicle_type=slot.vehicle_type,
        is_active=slot.is_active,
        status=eff,
    )


def set_slot_status(db: Session, slot_id: int, *, is_active: bool) -> SlotOut:
    slot_lookup = db.get(ParkingSlot, slot_id)
    if slot_lookup is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")

    area = db.scalar(
        select(ParkingArea)
        .where(ParkingArea.area_id == slot_lookup.area_id)
        .with_for_update()
    )
    slot = db.scalar(
        select(ParkingSlot).where(ParkingSlot.slot_id == slot_id).with_for_update()
    )
    assert area is not None and slot is not None

    expire_due_reservations(db, commit=False)

    if not is_active:
        claim = db.scalar(select(LiveClaim).where(LiveClaim.slot_id == slot.slot_id))
        if claim is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate a slot that is currently reserved or occupied.",
            )
    else:
        if not area.is_active:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot reactivate a slot while its parking area is inactive.",
            )

    slot.is_active = is_active
    slot.updated_at = utcnow()
    db.commit()
    db.refresh(slot)
    eff = "available" if (area.is_active and slot.is_active) else "inactive"
    return SlotOut(
        slot_id=slot.slot_id,
        area_id=slot.area_id,
        slot_number=slot.slot_number,
        vehicle_type=slot.vehicle_type,
        is_active=slot.is_active,
        status=eff,
    )


def _serialize_admin_user(db: Session, user: User) -> AdminUserOut:
    assigned: list[AssignedAreaBrief] = []
    if user.role == UserRole.ATTENDANT:
        areas = db.scalars(
            select(ParkingArea)
            .join(AttendantArea, AttendantArea.area_id == ParkingArea.area_id)
            .where(AttendantArea.user_id == user.user_id)
            .order_by(ParkingArea.name.asc())
        ).all()
        assigned = [
            AssignedAreaBrief(
                area_id=a.area_id,
                name=a.name,
                location=a.location,
                is_active=a.is_active,
            )
            for a in areas
        ]

    vehicle_count = 0
    has_live = False
    if user.role == UserRole.DRIVER:
        vids = list(
            db.scalars(select(Vehicle.vehicle_id).where(Vehicle.owner_id == user.user_id)).all()
        )
        vehicle_count = len(vids)
        if vids:
            cnt = db.scalar(
                select(func.count(LiveClaim.claim_id)).where(LiveClaim.vehicle_id.in_(vids))
            )
            has_live = bool(cnt and cnt > 0)
        if not has_live:
            res_cnt = db.scalar(
                select(func.count(Reservation.reservation_id)).where(
                    Reservation.user_id == user.user_id,
                    Reservation.status == ReservationStatus.CONFIRMED,
                )
            )
            has_live = bool(res_cnt and res_cnt > 0)

    return AdminUserOut(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        created_at=to_utc_iso(user.created_at) or "",
        assigned_areas=assigned,
        vehicle_count=vehicle_count,
        has_live_claim=has_live,
    )


def list_admin_users(
    db: Session, *, role: UserRole | None = None, q: str | None = None
) -> list[AdminUserOut]:
    expire_due_reservations(db)
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.name.ilike(pat), User.email.ilike(pat)))
    users = db.scalars(stmt.order_by(User.role.asc(), User.name.asc())).all()
    return [_serialize_admin_user(db, u) for u in users]


def create_attendant(
    db: Session,
    *,
    name: str,
    email: str,
    phone: str | None,
    password: str,
    area_ids: list[int],
) -> AdminUserOut:
    unique_area_ids = sorted(set(area_ids))
    if not unique_area_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Attendant must be assigned to at least one active parking area.",
        )

    areas = db.scalars(
        select(ParkingArea).where(ParkingArea.area_id.in_(unique_area_ids))
    ).all()
    if len(areas) != len(unique_area_ids) or any(not a.is_active for a in areas):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All assigned parking areas must exist and be active.",
        )

    norm_email = email.strip().lower()
    if db.scalar(select(User).where(User.email == norm_email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utcnow()
    user = User(
        name=name.strip(),
        email=norm_email,
        phone=phone.strip() if phone else None,
        password_hash=hash_password(password),
        role=UserRole.ATTENDANT,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        db.flush()
        for aid in unique_area_ids:
            db.add(AttendantArea(user_id=user.user_id, area_id=aid, assigned_at=now))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create attendant account due to conflicting data.",
        )
    db.refresh(user)
    return _serialize_admin_user(db, user)


def update_attendant_areas(db: Session, user_id: int, *, area_ids: list[int]) -> AdminUserOut:
    user = db.get(User, user_id)
    if user is None or user.role != UserRole.ATTENDANT:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendant not found.")

    unique_area_ids = sorted(set(area_ids))
    if unique_area_ids:
        areas = db.scalars(
            select(ParkingArea).where(ParkingArea.area_id.in_(unique_area_ids))
        ).all()
        if len(areas) != len(unique_area_ids) or any(not a.is_active for a in areas):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="All assigned parking areas must exist and be active.",
            )

    existing_links = db.scalars(
        select(AttendantArea).where(AttendantArea.user_id == user_id)
    ).all()
    for link in existing_links:
        db.delete(link)
    db.flush()

    now = utcnow()
    for aid in unique_area_ids:
        db.add(AttendantArea(user_id=user_id, area_id=aid, assigned_at=now))
    db.commit()
    return _serialize_admin_user(db, user)


def set_user_status(
    db: Session, acting_admin: User, target_user_id: int, *, is_active: bool
) -> AdminUserOut:
    expire_due_reservations(db, commit=False)
    user = db.scalar(select(User).where(User.user_id == target_user_id).with_for_update())
    if user is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.user_id == acting_admin.user_id or user.role == UserRole.ADMIN:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrator accounts cannot be deactivated here.",
        )

    if not is_active and user.role == UserRole.DRIVER:
        vids = list(
            db.scalars(select(Vehicle.vehicle_id).where(Vehicle.owner_id == user.user_id)).all()
        )
        has_live = False
        if vids:
            cnt = db.scalar(
                select(func.count(LiveClaim.claim_id)).where(LiveClaim.vehicle_id.in_(vids))
            )
            has_live = bool(cnt and cnt > 0)
        if not has_live:
            res_cnt = db.scalar(
                select(func.count(Reservation.reservation_id)).where(
                    Reservation.user_id == user.user_id,
                    Reservation.status == ReservationStatus.CONFIRMED,
                )
            )
            has_live = bool(res_cnt and res_cnt > 0)
        if has_live:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate driver account while a live booking or parking session exists.",
            )

    user.is_active = is_active
    user.updated_at = utcnow()
    if not is_active:
        revoke_all_user_sessions(db, user.user_id)
    db.commit()
    db.refresh(user)
    return _serialize_admin_user(db, user)
