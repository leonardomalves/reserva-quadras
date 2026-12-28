# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        helpers.py
# @description Shared test data, clock and database helpers.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from sqlalchemy import text

from quadras.models import User
from quadras.security import hash_password

BACKEND_DIR = Path(__file__).resolve().parents[1]
JWT_KEY = "chave-de-teste-com-mais-de-trinta-e-dois-caracteres"
# 12:00 de 01/01/2030 em São Paulo: amanhã é 02/01/2030.
DEFAULT_INSTANT = dt.datetime(2030, 1, 1, 15, 0, tzinfo=dt.timezone.utc)
TOMORROW = "2030-01-02"
ADMIN_EMAIL = "admin@quadras.test"
ADMIN_PASSWORD = "senha-admin-123"
ATTENDANT_EMAIL = "atendente@quadras.test"
ATTENDANT_PASSWORD = "senha-atendente-123"


class FakeClock:
    """Injectable UTC clock; tests move it to test day boundaries."""

    def __init__(self, instant: dt.datetime) -> None:
        self.instant = instant

    def __call__(self) -> dt.datetime:
        return self.instant


def reserva(
    court_id: int = 1,
    hour: int = 19,
    name: str = "Ana",
    day: str = TOMORROW,
    **extra: Any,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "court_id": court_id,
        "date": day,
        "hour": hour,
        "customer_name": name,
    }
    body.update(extra)
    return body


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def criar_usuario(app: Any, email: str, password: str, role: str, active: bool = True) -> int:
    with app.extensions["db_session_factory"]() as session:
        user = User(
            email=email,
            password_hash=hash_password(password),
            role=role,
            active=active,
        )
        session.add(user)
        session.commit()
        return user.id


def login(client: Any, email: str, password: str) -> str:
    resposta = client.post("/auth/login", json={"email": email, "password": password})
    assert resposta.status_code == 200, resposta.get_json()
    return resposta.get_json()["access_token"]


def sql(app: Any, statement: str, **params: Any) -> None:
    with app.extensions["db_engine"].begin() as conn:
        conn.execute(text(statement), params)


def scalar(app: Any, statement: str, **params: Any) -> Any:
    with app.extensions["db_engine"].connect() as conn:
        return conn.execute(text(statement), params).scalar_one()


def rows(app: Any, statement: str, **params: Any) -> list[tuple[Any, ...]]:
    with app.extensions["db_engine"].connect() as conn:
        return [tuple(linha) for linha in conn.execute(text(statement), params).all()]


def contar_ativas(app: Any) -> int:
    return scalar(app, "SELECT count(*) FROM reservations WHERE status IN ('pending', 'confirmed')")


def contar_todas(app: Any) -> int:
    return scalar(app, "SELECT count(*) FROM reservations")


def marcar_vencida(app: Any, reservation_id: str) -> None:
    """Moves the TTL into the past using the database clock; no sleeps."""
    sql(
        app,
        "UPDATE reservations SET expires_at = clock_timestamp() - interval '1 second' "
        "WHERE id = CAST(:id AS uuid)",
        id=reservation_id,
    )
