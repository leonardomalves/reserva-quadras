# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        models.py
# @description SQLAlchemy models for courts, reservations and staff users, with the DB-level rules.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ACTIVE_SLOT_INDEX = "uq_reservations_active_slot"


class Base(DeclarativeBase):
    """Declarative base. Constraint names are fixed: the service matches them to map errors."""


class Court(Base):
    __tablename__ = "courts"
    __table_args__ = (UniqueConstraint("name", name="uq_courts_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint("role IN ('admin', 'atendente')", name="ck_users_role"),
        CheckConstraint("email = lower(email)", name="ck_users_email_minusculo"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("hour BETWEEN 8 AND 21", name="ck_reservations_hour"),
        CheckConstraint(
            "char_length(customer_name) BETWEEN 1 AND 80",
            name="ck_reservations_customer_name",
        ),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'expired', 'cancelled')",
            name="ck_reservations_status",
        ),
        Index(
            ACTIVE_SLOT_INDEX,
            "court_id",
            "date",
            "hour",
            unique=True,
            postgresql_where=text("status IN ('pending', 'confirmed')"),
        ),
        Index("ix_reservations_client_date", "client_id", "date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    court_id: Mapped[int] = mapped_column(ForeignKey("courts.id"), nullable=False)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    hour: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(80), nullable=False)
    client_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
