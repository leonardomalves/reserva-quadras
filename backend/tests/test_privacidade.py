# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_privacidade.py
# @description Privacy of public slots, the client's own reservations and the alert (CA11).
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from typing import Any

from tests.helpers import reserva


def test_CA11_slots_publicos_nao_expoe_nomes_nem_donos(client: Any) -> None:
    client.post("/reservations", json=reserva(hour=19, name="Ana Secreta"))
    corpo_texto = client.get("/slots").get_data(as_text=True)

    assert "Ana Secreta" not in corpo_texto
    assert "customer_name" not in corpo_texto
    assert "client_id" not in corpo_texto
    assert "status" not in corpo_texto
    corpo = client.get("/slots").get_json()
    assert all(set(quadra) == {"id", "name", "slots"} for quadra in corpo["courts"])
    assert all(set(slot) == {"hour", "available"} for q in corpo["courts"] for slot in q["slots"])


def test_CA11_alerta_mostra_so_as_reservas_do_proprio_cliente(client: Any, app: Any) -> None:
    outro = app.test_client()
    assert outro.post("/reservations", json=reserva(court_id=2, hour=9, name="Bruno")).status_code == 201
    assert client.post("/reservations", json=reserva(court_id=1, hour=19, name="Ana")).status_code == 201

    alerta = client.post("/reservations", json=reserva(court_id=1, hour=20, name="Ana"))

    assert alerta.status_code == 409
    detalhes = alerta.get_json()["error"]["details"]
    assert detalhes["reservations"] == [{"court_name": "Quadra 1", "hour": 19}]
    assert "Bruno" not in alerta.get_data(as_text=True)
    assert "Quadra 2" not in alerta.get_data(as_text=True)


def test_CA11_minhas_reservas_nao_mostram_reservas_de_outro_cliente(client: Any, app: Any) -> None:
    outro = app.test_client()
    outro.post("/reservations", json=reserva(hour=10, name="Carla"))
    client.post("/reservations", json=reserva(hour=11, name="Ana"))

    minhas = client.get("/my-reservations").get_json()["reservations"]
    outras = outro.get("/my-reservations").get_json()["reservations"]

    assert [r["customer_name"] for r in minhas] == ["Ana"]
    assert [r["customer_name"] for r in outras] == ["Carla"]


def test_CA11_alerta_de_cliente_sem_reserva_ativa_nao_existe(client: Any, app: Any) -> None:
    outro = app.test_client()
    outro.post("/reservations", json=reserva(hour=15, name="Bruno"))

    resposta = client.post("/reservations", json=reserva(hour=16, name="Ana"))

    assert resposta.status_code == 201
    assert "Bruno" not in resposta.get_data(as_text=True)
