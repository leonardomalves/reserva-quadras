# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_virada_dia.py
# @description Slot grid, day rule in America/Sao_Paulo and the day boundary, with an injected clock (CA5).
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from typing import Any

from tests.helpers import FakeClock, reserva


def test_CA5_horarios_fora_da_grade_sao_recusados(client: Any) -> None:
    for hora in (7, 22, "19", None, 19.0, True):
        resposta = client.post("/reservations", json=reserva(hour=hora))
        assert resposta.status_code == 422, hora
        assert "hour" in resposta.get_json()["error"]["details"]["fields"], hora


def app_client_novo(client: Any) -> Any:
    """Cliente com cookie próprio: mesmo app, sem o cookie do cliente atual."""
    return client.application.test_client()


def test_CA5_primeiro_e_ultimo_horario_da_grade_sao_aceitos(client: Any) -> None:
    assert client.post("/reservations", json=reserva(hour=8)).status_code == 201
    # Outro cliente, para não cair no alerta de reserva do mesmo dia (RN7).
    assert app_client_novo(client).post("/reservations", json=reserva(hour=21)).status_code == 201


def test_CA5_outro_dia_e_recusado(client: Any) -> None:
    for dia in ("2030-01-01", "2030-01-03", "30-01-02", "2030-13-02", "amanha"):
        resposta = client.post("/reservations", json=reserva(day=dia))
        assert resposta.status_code == 422, dia
        assert "date" in resposta.get_json()["error"]["details"]["fields"], dia


def test_CA5_quadra_inexistente_e_recusada(client: Any) -> None:
    resposta = client.post("/reservations", json=reserva(court_id=99))
    assert resposta.status_code == 422
    assert "court_id" in resposta.get_json()["error"]["details"]["fields"]


def test_CA5_virada_do_dia_em_sao_paulo(client: Any, clock: FakeClock) -> None:
    # 23:59:30 de 01/01 em São Paulo; em UTC já é 02/01, mas o dia de referência é o de São Paulo.
    clock.instant = dt.datetime(2030, 1, 2, 2, 59, 30, tzinfo=dt.timezone.utc)
    assert client.get("/slots").get_json()["date"] == "2030-01-02"
    assert client.post("/reservations", json=reserva(day="2030-01-02")).status_code == 201
    assert client.post("/reservations", json=reserva(day="2030-01-03", hour=20)).status_code == 422

    # 00:00:30 de 02/01 em São Paulo: agora o amanhã é 03/01.
    clock.instant = dt.datetime(2030, 1, 2, 3, 0, 30, tzinfo=dt.timezone.utc)
    assert client.get("/slots").get_json()["date"] == "2030-01-03"
    assert client.post("/reservations", json=reserva(day="2030-01-02", hour=18)).status_code == 422
    assert client.post("/reservations", json=reserva(day="2030-01-03", hour=18)).status_code == 201
