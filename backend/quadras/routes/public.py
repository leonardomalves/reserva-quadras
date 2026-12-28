# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        public.py
# @description Public routes: health, slots, reservation creation and the client's own reservations.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from flask import Blueprint, jsonify

from ..client import ensure_client_id
from ..clock import now_utc, tomorrow
from ..db import get_session
from ..reservations import create_reservation, list_client_active, list_slots
from ..validation import parse_reservation, read_json_object

bp = Blueprint("public", __name__)


@bp.get("/health")
def health():
    return jsonify({"status": "ok"})


@bp.get("/slots")
def slots():
    ensure_client_id()
    day = tomorrow(now_utc())
    return jsonify(list_slots(get_session(), day))


@bp.post("/reservations")
def create():
    client_id = ensure_client_id()
    day = tomorrow(now_utc())
    body = read_json_object()
    request_data = parse_reservation(body, day)
    reservation = create_reservation(get_session(), client_id, request_data)
    return jsonify(reservation), 201


@bp.get("/my-reservations")
def mine():
    client_id = ensure_client_id()
    day = tomorrow(now_utc())
    reservations = list_client_active(get_session(), client_id, day)
    return jsonify({"reservations": reservations})
