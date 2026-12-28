# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_contrato_e_schema.py
# @description Error envelope for every failure, health, database constraints from the migration, and the idempotent seed.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError

from quadras.seed import SeedError, seed_entries_from_env, seed_users
from tests.helpers import contar_todas, reserva, rows, scalar, sql


def test_health_responde_ok(client: Any) -> None:
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"status": "ok"}


def test_erros_404_405_e_json_invalido_seguem_o_contrato(client: Any) -> None:
    nao_existe = client.get("/rota-que-nao-existe")
    assert nao_existe.status_code == 404
    assert nao_existe.get_json()["error"]["code"] == "not_found"
    assert nao_existe.get_json()["error"]["details"] == {}

    metodo = client.put("/slots")
    assert metodo.status_code == 405
    assert metodo.get_json()["error"]["code"] == "method_not_allowed"

    invalido = client.post("/reservations", data="{nao é json", content_type="application/json")
    assert invalido.status_code == 400
    assert invalido.get_json()["error"]["code"] == "invalid_json"

    lista = client.post("/reservations", json=["não", "é", "objeto"])
    assert lista.status_code == 422
    assert lista.get_json()["error"]["code"] == "validation_error"


def test_erro_interno_responde_500_sem_vazar_detalhes(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from quadras.routes import public

    def explode(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("segredo-interno-do-banco")

    monkeypatch.setattr(public, "list_slots", explode)

    resposta = client.get("/slots")

    assert resposta.status_code == 500
    corpo = resposta.get_json()
    assert corpo["error"]["code"] == "internal_error"
    assert "segredo-interno" not in resposta.get_data(as_text=True)


def test_cookie_client_id_e_criado_httponly_e_lax(client: Any) -> None:
    resposta = client.get("/slots")
    cookie = resposta.headers.get("Set-Cookie", "")
    assert cookie.startswith("client_id=")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_cookie_invalido_e_substituido(client: Any) -> None:
    client.set_cookie("client_id", "lixo")
    resposta = client.get("/slots")
    assert resposta.headers.get("Set-Cookie", "").startswith("client_id=")
    assert "lixo" not in resposta.headers.get("Set-Cookie", "")


def test_migracao_cria_as_duas_quadras(app: Any) -> None:
    assert [linha[0] for linha in rows(app, "SELECT name FROM courts ORDER BY id")] == [
        "Quadra 1",
        "Quadra 2",
    ]


def test_check_de_horario_e_do_banco(app: Any) -> None:
    with pytest.raises(IntegrityError):
        sql(
            app,
            "INSERT INTO reservations (id, court_id, date, hour, customer_name, client_id, status, expires_at, created_at) "
            "VALUES (gen_random_uuid(), 1, '2030-01-02', 7, 'X', gen_random_uuid(), 'pending', now(), now())",
        )


def test_indice_parcial_so_vale_para_reservas_ativas(client: Any, app: Any) -> None:
    primeira = client.post("/reservations", json=reserva(hour=14)).get_json()
    sql(app, "UPDATE reservations SET status = 'cancelled' WHERE id = CAST(:id AS uuid)", id=primeira["id"])

    # Cancelada não ocupa o índice parcial: outra reserva ativa no mesmo horário cabe.
    assert client.post("/reservations", json=reserva(hour=14, name="Outra")).status_code == 201
    assert contar_todas(app) == 2


def test_seed_e_idempotente_e_exige_as_variaveis(app: Any) -> None:
    env = {
        "SEED_ADMIN_EMAIL": "Admin@Quadras.test",
        "SEED_ADMIN_PASSWORD": "senha-seed-admin",
        "SEED_ATTENDANT_EMAIL": "atendente@quadras.test",
        "SEED_ATTENDANT_PASSWORD": "senha-seed-atend",
    }
    entradas = seed_entries_from_env(env)
    session = app.extensions["db_session_factory"]()
    try:
        primeira = seed_users(session, entradas)
        segunda = seed_users(session, entradas)
    finally:
        session.close()

    assert all("criado" in m for m in primeira)
    assert all("já existe" in m for m in segunda)
    assert scalar(app, "SELECT count(*) FROM users") == 2
    assert scalar(app, "SELECT role FROM users WHERE email = 'admin@quadras.test'") == "admin"

    with pytest.raises(SeedError):
        seed_entries_from_env({"SEED_ADMIN_EMAIL": "x@y.test"})
    with pytest.raises(SeedError):
        seed_entries_from_env({**env, "SEED_ADMIN_PASSWORD": "curta"})


def test_entradas_que_o_banco_nao_aceita_viram_422(app: Any) -> None:
    client = app.test_client()
    for corpo in (reserva(court_id=10**20), reserva(name="A\x00na")):
        assert client.post("/reservations", json=corpo).status_code == 422
    login_invalido = {"email": "a\x00@b.co", "password": "qualquer-senha"}
    assert client.post("/auth/login", json=login_invalido).status_code == 422
