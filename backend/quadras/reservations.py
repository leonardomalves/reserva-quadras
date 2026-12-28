# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        reservations.py
# @description Reservation rules: slot listing, creation in one transaction, confirmation, cancellation.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import and_, case, func, literal, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .clock import HOURS, RESERVATION_TTL, iso_utc
from .errors import ApiError
from .models import ACTIVE_SLOT_INDEX, Court, Reservation
from .validation import ReservationRequest


def active_condition() -> Any:
    """RN4: confirmed, or pending and still inside its TTL according to the database clock."""
    return or_(
        Reservation.status == "confirmed",
        and_(Reservation.status == "pending", Reservation.expires_at > func.clock_timestamp()),
    )


def displayed_status() -> Any:
    """A pending reservation past its TTL is shown as expired."""
    return case(
        (
            and_(Reservation.status == "pending", Reservation.expires_at <= func.clock_timestamp()),
            "expired",
        ),
        else_=Reservation.status,
    )


def database_now(session: Session) -> dt.datetime:
    return session.execute(select(func.clock_timestamp())).scalar_one()


def _listing() -> Any:
    return select(Reservation, Court.name, displayed_status()).join(
        Court, Court.id == Reservation.court_id
    )


def _serialize(row: Any, server_time: dt.datetime) -> dict[str, Any]:
    reservation, court_name, status = row
    return {
        "id": str(reservation.id),
        "court_id": reservation.court_id,
        "court_name": court_name,
        "date": reservation.date.isoformat(),
        "hour": reservation.hour,
        "customer_name": reservation.customer_name,
        "status": status,
        "expires_at": iso_utc(reservation.expires_at),
        "server_time": iso_utc(server_time),
    }


def _slot_taken() -> ApiError:
    return ApiError(409, "slot_taken", "Este horário acabou de ser reservado. Escolha outro.")


def is_active_slot_violation(exc: IntegrityError) -> bool:
    """True only for the unique index of active slots; other integrity errors are not hidden."""
    orig = exc.orig
    diag = getattr(orig, "diag", None)
    return (
        getattr(orig, "sqlstate", None) == "23505"
        and getattr(diag, "constraint_name", None) == ACTIVE_SLOT_INDEX
    )


def list_slots(session: Session, day: dt.date) -> dict[str, Any]:
    courts = session.scalars(select(Court).order_by(Court.id)).all()
    taken = {
        (court_id, hour)
        for court_id, hour in session.execute(
            select(Reservation.court_id, Reservation.hour).where(
                Reservation.date == day, active_condition()
            )
        ).all()
    }
    return {
        "date": day.isoformat(),
        "courts": [
            {
                "id": court.id,
                "name": court.name,
                "slots": [
                    {"hour": hour, "available": (court.id, hour) not in taken} for hour in HOURS
                ],
            }
            for court in courts
        ],
    }


def create_reservation(
    session: Session, client_id: uuid.UUID, request: ReservationRequest
) -> dict[str, Any]:
    """Creates a pending reservation in one transaction, following the order in the specification."""
    try:
        # Serializes requests of the same client and day, so parallel ones cannot skip the alert (RN7).
        session.execute(
            select(
                func.pg_advisory_xact_lock(
                    func.hashtextextended(f"{client_id}:{request.date.isoformat()}", 0)
                )
            )
        )

        court = session.get(Court, request.court_id)
        if court is None:
            raise ApiError(
                422,
                "validation_error",
                "Dados inválidos.",
                {"fields": {"court_id": "Quadra inexistente."}},
            )

        # (2) a pending reservation of this slot whose TTL has passed stops holding it.
        session.execute(
            update(Reservation)
            .where(
                Reservation.court_id == request.court_id,
                Reservation.date == request.date,
                Reservation.hour == request.hour,
                Reservation.status == "pending",
                Reservation.expires_at <= func.clock_timestamp(),
            )
            .values(status="expired")
            .execution_options(synchronize_session=False)
        )

        # (3) slot already held by an active reservation.
        occupied = session.scalar(
            select(Reservation.id)
            .where(
                Reservation.court_id == request.court_id,
                Reservation.date == request.date,
                Reservation.hour == request.hour,
                active_condition(),
            )
            .limit(1)
        )
        if occupied is not None:
            raise _slot_taken()

        # (4) the client already has an active reservation that day: alert, write nothing.
        if not request.confirm_multiple:
            existing = session.execute(
                select(Court.name, Reservation.hour)
                .join(Court, Court.id == Reservation.court_id)
                .where(
                    Reservation.client_id == client_id,
                    Reservation.date == request.date,
                    active_condition(),
                )
                .order_by(Reservation.hour, Court.name)
            ).all()
            if existing:
                raise ApiError(
                    409,
                    "multiple_confirmation_required",
                    "Você já tem reserva neste dia. Confirme para reservar outro horário.",
                    {
                        "same_hour": any(hour == request.hour for _, hour in existing),
                        "reservations": [
                            {"court_name": name, "hour": hour} for name, hour in existing
                        ],
                    },
                )

        # (5) insert; a violation of the active-slot index is a lost race, i.e. slot_taken.
        reservation = Reservation(
            court_id=request.court_id,
            date=request.date,
            hour=request.hour,
            customer_name=request.customer_name,
            client_id=client_id,
            status="pending",
            expires_at=func.clock_timestamp() + literal(RESERVATION_TTL),
            created_at=func.clock_timestamp(),
        )
        try:
            with session.begin_nested():
                session.add(reservation)
                session.flush()
        except IntegrityError as exc:
            if is_active_slot_violation(exc):
                raise _slot_taken() from exc
            raise

        session.refresh(reservation)
        server_time = database_now(session)
        session.commit()
    except Exception:
        session.rollback()
        raise

    return {
        "id": str(reservation.id),
        "court_id": court.id,
        "court_name": court.name,
        "date": reservation.date.isoformat(),
        "hour": reservation.hour,
        "customer_name": reservation.customer_name,
        "status": "pending",
        "expires_at": iso_utc(reservation.expires_at),
        "server_time": iso_utc(server_time),
    }


def get_reservation_view(session: Session, reservation_id: uuid.UUID) -> dict[str, Any]:
    server_time = database_now(session)
    row = session.execute(_listing().where(Reservation.id == reservation_id)).one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Reserva não encontrada.")
    return _serialize(row, server_time)


def confirm_reservation(session: Session, reservation_id: uuid.UUID) -> dict[str, Any]:
    """Atomic UPDATE: only a pending reservation still inside its TTL can be confirmed (RN6)."""
    try:
        confirmed = session.execute(
            update(Reservation)
            .where(
                Reservation.id == reservation_id,
                Reservation.status == "pending",
                Reservation.expires_at > func.clock_timestamp(),
            )
            .values(status="confirmed")
            .returning(Reservation.id)
            .execution_options(synchronize_session=False)
        ).first()
        if confirmed is None:
            if _reservation_missing(session, reservation_id):
                raise ApiError(404, "not_found", "Reserva não encontrada.")
            raise ApiError(
                409,
                "reservation_not_confirmable",
                "Esta reserva não pode ser confirmada: o prazo venceu ou ela já foi tratada.",
            )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return get_reservation_view(session, reservation_id)


def cancel_reservation(session: Session, reservation_id: uuid.UUID) -> dict[str, Any]:
    try:
        cancelled = session.execute(
            update(Reservation)
            .where(Reservation.id == reservation_id, active_condition())
            .values(status="cancelled")
            .returning(Reservation.id)
            .execution_options(synchronize_session=False)
        ).first()
        if cancelled is None:
            if _reservation_missing(session, reservation_id):
                raise ApiError(404, "not_found", "Reserva não encontrada.")
            raise ApiError(
                409,
                "reservation_not_cancellable",
                "Esta reserva já não está ativa.",
            )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return get_reservation_view(session, reservation_id)


def _reservation_missing(session: Session, reservation_id: uuid.UUID) -> bool:
    return session.scalar(select(Reservation.id).where(Reservation.id == reservation_id)) is None


def list_day(session: Session, day: dt.date) -> list[dict[str, Any]]:
    server_time = database_now(session)
    rows = session.execute(
        _listing()
        .where(Reservation.date == day)
        .order_by(Reservation.court_id, Reservation.hour, Reservation.created_at)
    ).all()
    return [_serialize(row, server_time) for row in rows]


def list_client_active(
    session: Session, client_id: uuid.UUID, day: dt.date
) -> list[dict[str, Any]]:
    server_time = database_now(session)
    rows = session.execute(
        _listing()
        .where(
            Reservation.client_id == client_id,
            Reservation.date == day,
            active_condition(),
        )
        .order_by(Reservation.hour, Court.name)
    ).all()
    return [_serialize(row, server_time) for row in rows]
