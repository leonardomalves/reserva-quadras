# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        test_concorrencia.py
# @description Real parallel requests on separate connections: slot races, expired-slot races and the last-admin race (CA3, CA4).
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from typing import Any

from tests.helpers import (
    auth,
    contar_ativas,
    contar_todas,
    criar_usuario,
    login,
    marcar_vencida,
    reserva,
    scalar,
)


def _corrida(app: Any, tarefas: list[Callable[[Any], Any]]) -> list[Any]:
    """Runs each task in its own thread with its own test client, all released at the same instant."""
    barreira = threading.Barrier(len(tarefas))
    resultados: list[Any] = [None] * len(tarefas)
    erros: list[BaseException] = []

    def executa(indice: int) -> None:
        try:
            barreira.wait(timeout=15)
            resultados[indice] = tarefas[indice](app.test_client())
        except BaseException as exc:  # noqa: BLE001 - reported below, never swallowed
            erros.append(exc)

    threads = [threading.Thread(target=executa, args=(i,)) for i in range(len(tarefas))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert not erros, erros
    assert all(not thread.is_alive() for thread in threads)
    return resultados


def test_CA3_pedidos_simultaneos_para_o_mesmo_horario_so_um_vence(app: Any) -> None:
    tarefas = [
        (lambda c, i=i: c.post("/reservations", json=reserva(name=f"Cliente {i}")))
        for i in range(12)
    ]

    respostas = _corrida(app, tarefas)

    codigos = sorted(r.status_code for r in respostas)
    assert codigos == [201] + [409] * 11
    perdedoras = [r.get_json()["error"]["code"] for r in respostas if r.status_code == 409]
    assert set(perdedoras) == {"slot_taken"}
    assert contar_ativas(app) == 1


def test_CA3_disputa_por_horario_com_reserva_vencida(app: Any) -> None:
    vencida = app.test_client().post("/reservations", json=reserva(hour=10)).get_json()
    marcar_vencida(app, vencida["id"])
    assert contar_ativas(app) == 1

    tarefas = [
        (lambda c, i=i: c.post("/reservations", json=reserva(hour=10, name=f"Pessoa {i}")))
        for i in range(8)
    ]
    respostas = _corrida(app, tarefas)

    vencedoras = [r for r in respostas if r.status_code == 201]
    assert len(vencedoras) == 1
    assert {r.get_json()["error"]["code"] for r in respostas if r.status_code == 409} == {
        "slot_taken"
    }
    assert contar_ativas(app) == 1
    assert contar_todas(app) == 2
    assert app.test_client().post("/reservations", json=reserva(hour=10)).status_code == 409


def test_CA3_violacao_do_indice_vira_slot_taken_e_nao_500(app: Any) -> None:
    tarefas = [
        (lambda c, i=i: c.post("/reservations", json=reserva(hour=12, name=f"Par {i}")))
        for i in range(2)
    ]
    respostas = _corrida(app, tarefas)
    assert sorted(r.status_code for r in respostas) == [201, 409]
    assert all(r.status_code != 500 for r in respostas)


def test_CA6_ultimo_admin_resiste_a_pedidos_simultaneos(app: Any) -> None:
    primeiro = criar_usuario(app, "admin1@quadras.test", "senha-admin-1", "admin")
    segundo = criar_usuario(app, "admin2@quadras.test", "senha-admin-2", "admin")
    token_1 = login(app.test_client(), "admin1@quadras.test", "senha-admin-1")
    token_2 = login(app.test_client(), "admin2@quadras.test", "senha-admin-2")

    tarefas = [
        lambda c: c.patch(f"/users/{segundo}", json={"active": False}, headers=auth(token_1)),
        lambda c: c.patch(f"/users/{primeiro}", json={"active": False}, headers=auth(token_2)),
    ]
    respostas = _corrida(app, tarefas)

    assert sorted(r.status_code for r in respostas) == [200, 409]
    perdedora = next(r for r in respostas if r.status_code == 409)
    assert perdedora.get_json()["error"]["code"] == "last_admin"
    ativos = scalar(app, "SELECT count(*) FROM users WHERE role = 'admin' AND active")
    assert ativos == 1


def test_CA8_pedidos_simultaneos_do_mesmo_cliente_nao_furam_o_alerta(app: Any) -> None:
    cookie = str(uuid.uuid4())

    def pedido(client: Any, hour: int) -> Any:
        client.set_cookie("client_id", cookie)
        return client.post("/reservations", json=reserva(hour=hour))

    respostas = _corrida(app, [(lambda c, h=h: pedido(c, h)) for h in range(10, 16)])

    assert sorted(r.status_code for r in respostas) == [201] + [409] * 5
    codigos = {r.get_json()["error"]["code"] for r in respostas if r.status_code == 409}
    assert codigos == {"multiple_confirmation_required"}
    assert contar_todas(app) == 1
