# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_permissoes.py
# @description Authentication and the role matrix: 401 vs 403, role read from the database, login errors (CA6).
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

import pytest
from flask_jwt_extended import create_access_token

from tests.helpers import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    ATTENDANT_EMAIL,
    ATTENDANT_PASSWORD,
    auth,
    criar_usuario,
    login,
    sql,
)

RESERVA_INEXISTENTE = str(uuid.UUID(int=1))

PROTEGIDAS: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "/auth/me", None),
    ("GET", "/reservations", None),
    ("POST", f"/reservations/{RESERVA_INEXISTENTE}/confirm", None),
    ("DELETE", f"/reservations/{RESERVA_INEXISTENTE}", None),
    ("GET", "/users", None),
    ("POST", "/users", {"email": "novo@quadras.test", "password": "senha-nova-1", "role": "atendente"}),
    ("PATCH", "/users/1", {"active": False}),
]


def _chama(client: Any, metodo: str, caminho: str, corpo: dict[str, Any] | None, token: str | None):
    headers = auth(token) if token else {}
    return client.open(caminho, method=metodo, json=corpo, headers=headers)


@pytest.mark.parametrize(("metodo", "caminho", "corpo"), PROTEGIDAS)
def test_CA6_sem_token_retorna_401(client: Any, metodo: str, caminho: str, corpo: Any) -> None:
    resposta = _chama(client, metodo, caminho, corpo, None)

    assert resposta.status_code == 401
    assert resposta.get_json()["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(
    ("metodo", "caminho", "corpo"),
    [
        ("DELETE", f"/reservations/{RESERVA_INEXISTENTE}", None),
        ("GET", "/users", None),
        ("POST", "/users", {"email": "novo@quadras.test", "password": "senha-nova-1", "role": "admin"}),
        ("PATCH", "/users/1", {"active": False}),
    ],
)
def test_CA6_atendente_recebe_403_nas_acoes_de_admin(
    client: Any, atendente_token: str, metodo: str, caminho: str, corpo: Any
) -> None:
    resposta = _chama(client, metodo, caminho, corpo, atendente_token)

    assert resposta.status_code == 403
    assert resposta.get_json()["error"]["code"] == "forbidden"


def test_CA6_atendente_pode_ler_e_confirmar(client: Any, app: Any, atendente_token: str) -> None:
    assert client.get("/reservations", headers=auth(atendente_token)).status_code == 200
    assert client.get("/auth/me", headers=auth(atendente_token)).get_json()["user"]["role"] == "atendente"
    confirmar = client.post(f"/reservations/{RESERVA_INEXISTENTE}/confirm", headers=auth(atendente_token))
    assert confirmar.status_code == 404


def test_CA6_admin_acessa_o_que_o_papel_permite(client: Any, admin_token: str) -> None:
    assert client.get("/users", headers=auth(admin_token)).status_code == 200
    apagar = client.delete(f"/reservations/{RESERVA_INEXISTENTE}", headers=auth(admin_token))
    assert apagar.status_code == 404


def test_CA6_token_invalido_retorna_401(client: Any) -> None:
    assert client.get("/auth/me", headers=auth("nao-e-um-token")).status_code == 401


def test_CA6_token_expirado_retorna_401(app: Any, client: Any) -> None:
    with app.app_context():
        token = create_access_token(identity="1", expires_delta=dt.timedelta(seconds=-5))

    resposta = client.get("/auth/me", headers=auth(token))

    assert resposta.status_code == 401


def test_CA6_usuario_desativado_perde_o_acesso_com_token_ja_emitido(
    client: Any, app: Any
) -> None:
    user_id = criar_usuario(app, ATTENDANT_EMAIL, ATTENDANT_PASSWORD, "atendente")
    token = login(client, ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
    assert client.get("/auth/me", headers=auth(token)).status_code == 200

    sql(app, "UPDATE users SET active = false WHERE id = :id", id=user_id)

    assert client.get("/auth/me", headers=auth(token)).status_code == 401


def test_CA6_papel_e_lido_do_banco_a_cada_requisicao(client: Any, app: Any) -> None:
    user_id = criar_usuario(app, ADMIN_EMAIL, ADMIN_PASSWORD, "admin")
    token = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.get("/users", headers=auth(token)).status_code == 200

    # O token ainda diz que é admin, mas o banco já diz atendente.
    sql(app, "UPDATE users SET role = 'atendente' WHERE id = :id", id=user_id)

    assert client.get("/users", headers=auth(token)).status_code == 403


def test_login_com_senha_errada_usuario_inexistente_ou_inativo_responde_igual(
    client: Any, app: Any
) -> None:
    criar_usuario(app, ATTENDANT_EMAIL, ATTENDANT_PASSWORD, "atendente")
    criar_usuario(app, "inativo@quadras.test", "senha-inativa-1", "atendente", active=False)

    respostas = [
        client.post("/auth/login", json={"email": ATTENDANT_EMAIL, "password": "errada-123"}),
        client.post("/auth/login", json={"email": "ninguem@quadras.test", "password": "qualquer-1"}),
        client.post("/auth/login", json={"email": "inativo@quadras.test", "password": "senha-inativa-1"}),
    ]

    for resposta in respostas:
        assert resposta.status_code == 401
        assert resposta.get_json()["error"]["code"] == "invalid_credentials"
    assert len({r.get_data() for r in respostas}) == 1


def test_login_valida_campos_e_devolve_usuario(client: Any, app: Any) -> None:
    criar_usuario(app, ATTENDANT_EMAIL, ATTENDANT_PASSWORD, "atendente")

    sem_senha = client.post("/auth/login", json={"email": ATTENDANT_EMAIL})
    assert sem_senha.status_code == 422

    ok = client.post("/auth/login", json={"email": " ATENDENTE@quadras.test ", "password": ATTENDANT_PASSWORD})
    assert ok.status_code == 200
    corpo = ok.get_json()
    assert corpo["user"] == {"id": corpo["user"]["id"], "email": ATTENDANT_EMAIL, "role": "atendente"}
    assert corpo["access_token"]


def test_ultimo_admin_nao_pode_ser_removido_nem_rebaixado(client: Any, app: Any, admin_token: str) -> None:
    rebaixar = client.patch("/users/1", json={"role": "atendente"}, headers=auth(admin_token))
    desativar = client.patch("/users/1", json={"active": False}, headers=auth(admin_token))

    assert rebaixar.status_code == 409
    assert desativar.status_code == 409
    assert rebaixar.get_json()["error"]["code"] == "last_admin"


def test_admin_pode_rebaixar_outro_quando_ha_mais_de_um(client: Any, app: Any, admin_token: str) -> None:
    outro = criar_usuario(app, "segundo-admin@quadras.test", "senha-admin-2", "admin")

    resposta = client.patch(f"/users/{outro}", json={"role": "atendente"}, headers=auth(admin_token))

    assert resposta.status_code == 200
    assert resposta.get_json()["role"] == "atendente"


def test_criacao_de_usuario_valida_e_rejeita_email_repetido(client: Any, admin_token: str) -> None:
    fraca = client.post("/users", json={"email": "a@quadras.test", "password": "curta", "role": "atendente"}, headers=auth(admin_token))
    assert fraca.status_code == 422
    assert "password" in fraca.get_json()["error"]["details"]["fields"]

    criado = client.post(
        "/users",
        json={"email": "Maria@Quadras.test", "password": "senha-maria-1", "role": "atendente"},
        headers=auth(admin_token),
    )
    assert criado.status_code == 201
    assert criado.get_json()["email"] == "maria@quadras.test"

    repetido = client.post(
        "/users",
        json={"email": "maria@quadras.test", "password": "outra-senha-1", "role": "admin"},
        headers=auth(admin_token),
    )
    assert repetido.status_code == 409
    assert repetido.get_json()["error"]["code"] == "email_taken"
