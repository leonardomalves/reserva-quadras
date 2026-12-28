# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        0001_esquema_inicial.py
# @description Initial schema: courts, users, reservations with CHECKs, the partial unique index and the two courts.
#
# Copyright (c) 2026 Leonardo Lima

"""Esquema inicial: quadras, usuários, reservas, restrições e índice único parcial."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_esquema_inicial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "courts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.UniqueConstraint("name", name="uq_courts_name"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('admin', 'atendente')", name="ck_users_role"),
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_minusculo"),
    )
    op.create_table(
        "reservations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("court_id", sa.Integer(), sa.ForeignKey("courts.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("hour", sa.SmallInteger(), nullable=False),
        sa.Column("customer_name", sa.String(80), nullable=False),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("hour BETWEEN 8 AND 21", name="ck_reservations_hour"),
        sa.CheckConstraint(
            "char_length(customer_name) BETWEEN 1 AND 80",
            name="ck_reservations_customer_name",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'expired', 'cancelled')",
            name="ck_reservations_status",
        ),
    )
    op.create_index(
        "uq_reservations_active_slot",
        "reservations",
        ["court_id", "date", "hour"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'confirmed')"),
    )
    op.create_index("ix_reservations_client_date", "reservations", ["client_id", "date"])
    op.execute(
        "INSERT INTO courts (name) VALUES ('Quadra 1'), ('Quadra 2') ON CONFLICT (name) DO NOTHING"
    )


def downgrade() -> None:
    op.drop_index("ix_reservations_client_date", table_name="reservations")
    op.drop_index("uq_reservations_active_slot", table_name="reservations")
    op.drop_table("reservations")
    op.drop_table("users")
    op.drop_table("courts")
