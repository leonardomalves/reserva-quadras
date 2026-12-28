# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_reservas.py
# @description Reservation creation, TTL, confirmation and the multiple-reservation alert (CA2, CA4, CA8, CA9, CA10).
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from typing import Any

from tests.helpers import (
    TOMORROW,
    auth,
    contar_todas,
    marcar_vencida,
    reserva,
)


def _instante(texto: str) -> dt.datetime:
    return dt.datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def _horario_disponivel(client: Any, court_id: int, hour: int) -> bool:
    corpo = client.get("/slots").get_json()
    quadra = next(q for q in corpo["courts"] if q["id"] == court_id)
    slot = next(s for s in quadra["slots"] if s["hour"] == hour)
    return slot["available"]


def test_CA2_reserva_com_nome_prende_o_horario_por_10_minutos(client: Any) -> None:
    resposta = client.post("/reservations", json=reserva(name="  Ana  "))

    assert resposta.status_code == 201
    corpo = resposta.get_json()
    assert corpo["status"] == "pending"
    assert corpo["customer_name"] == "Ana"
    assert corpo["court_name"] == "Quadra 1"
    assert corpo["date"] == TOMORROW and corpo["hour"] == 19
    prazo = _instante(corpo["expires_at"]) - _instante(corpo["server_time"])
    assert dt.timedelta(minutes=9, seconds=58) <= prazo <= dt.timedelta(minutes=10, seconds=2)
    assert _horario_disponivel(client, 1, 19) is False


def test_CA2_sem_nome_retorna_422_e_nao_grava(client: Any, app: Any) -> None:
    corpo = reserva()
    del corpo["customer_name"]

    sem_campo = client.post("/reservations", json=corpo)
    so_espacos = client.post("/reservations", json=reserva(name="   "))

    for resposta in (sem_campo, so_espacos):
        assert resposta.status_code == 422
        erro = resposta.get_json()["error"]
        assert erro["code"] == "validation_error"
        assert "customer_name" in erro["details"]["fields"]
    assert contar_todas(app) == 0


def test_CA4_vencida_libera_o_horario_e_nao_pode_ser_confirmada(
    client: Any, app: Any, admin_token: str
) -> None:
    reservada = client.post("/reservations", json=reserva(name="Ana")).get_json()
    marcar_vencida(app, reservada["id"])
    outro = app.test_client()

    assert _horario_disponivel(outro, 1, 19) is True
    nova = outro.post("/reservations", json=reserva(name="Bruno"))
    assert nova.status_code == 201

    confirmar = client.post(
        f"/reservations/{reservada['id']}/confirm", headers=auth(admin_token)
    )
    assert confirmar.status_code == 409
    assert confirmar.get_json()["error"]["code"] == "reservation_not_confirmable"

    lista = client.get(f"/reservations?date={TOMORROW}", headers=auth(admin_token)).get_json()
    status = {r["id"]: r["status"] for r in lista["reservations"]}
    assert status[reservada["id"]] == "expired"


def test_CA4_reserva_dentro_do_prazo_pode_ser_confirmada(
    client: Any, admin_token: str
) -> None:
    reservada = client.post("/reservations", json=reserva()).get_json()

    confirmar = client.post(
        f"/reservations/{reservada['id']}/confirm", headers=auth(admin_token)
    )
    assert confirmar.status_code == 200
    assert confirmar.get_json()["status"] == "confirmed"
    segunda = client.post(
        f"/reservations/{reservada['id']}/confirm", headers=auth(admin_token)
    )
    assert segunda.status_code == 409


def test_CA8_alerta_nao_grava_nada_antes_da_confirmacao(client: Any, app: Any) -> None:
    assert client.post("/reservations", json=reserva(hour=19)).status_code == 201
    antes = contar_todas(app)

    resposta = client.post("/reservations", json=reserva(hour=20))

    assert resposta.status_code == 409
    erro = resposta.get_json()["error"]
    assert erro["code"] == "multiple_confirmation_required"
    assert erro["details"] == {
        "same_hour": False,
        "reservations": [{"court_name": "Quadra 1", "hour": 19}],
    }
    assert contar_todas(app) == antes
    assert _horario_disponivel(client, 1, 20) is True


def test_CA9_depois_de_confirmar_o_cliente_fica_com_as_duas_reservas(client: Any) -> None:
    assert client.post("/reservations", json=reserva(court_id=1, hour=19)).status_code == 201

    alerta = client.post("/reservations", json=reserva(court_id=2, hour=19))
    assert alerta.status_code == 409
    assert alerta.get_json()["error"]["details"]["same_hour"] is True

    confirmada = client.post(
        "/reservations", json=reserva(court_id=2, hour=19, confirm_multiple=True)
    )
    assert confirmada.status_code == 201

    minhas = client.get("/my-reservations").get_json()["reservations"]
    assert sorted((r["court_name"], r["hour"]) for r in minhas) == [
        ("Quadra 1", 19),
        ("Quadra 2", 19),
    ]


def test_CA10_cancelada_ou_vencida_nao_gera_alerta(
    client: Any, app: Any, admin_token: str
) -> None:
    primeira = client.post("/reservations", json=reserva(hour=19)).get_json()
    cancelada = client.delete(f"/reservations/{primeira['id']}", headers=auth(admin_token))
    assert cancelada.status_code == 200
    assert cancelada.get_json()["status"] == "cancelled"

    segunda = client.post("/reservations", json=reserva(hour=20)).get_json()
    marcar_vencida(app, segunda["id"])

    terceira = client.post("/reservations", json=reserva(hour=21))
    assert terceira.status_code == 201


def test_cancelar_reserva_ja_inativa_retorna_409(client: Any, app: Any, admin_token: str) -> None:
    reservada = client.post("/reservations", json=reserva()).get_json()
    assert client.delete(f"/reservations/{reservada['id']}", headers=auth(admin_token)).status_code == 200

    de_novo = client.delete(f"/reservations/{reservada['id']}", headers=auth(admin_token))

    assert de_novo.status_code == 409
    assert de_novo.get_json()["error"]["code"] == "reservation_not_cancellable"
