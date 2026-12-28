# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        staff.py
# @description Staff reservation routes: list by day, confirm payment and cancel.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request

from ..auth import staff_route
from ..clock import now_utc, tomorrow
from ..db import get_session
from ..permissions import RESERVATIONS_CANCEL, RESERVATIONS_CONFIRM, RESERVATIONS_READ
from ..reservations import cancel_reservation, confirm_reservation, list_day
from ..validation import parse_query_date

bp = Blueprint("staff_reservations", __name__)


@bp.get("/reservations")
@staff_route(RESERVATIONS_READ)
def list_reservations():
    day = parse_query_date(request.args.get("date"), tomorrow(now_utc()))
    return jsonify({"reservations": list_day(get_session(), day)})


@bp.post("/reservations/<uuid:reservation_id>/confirm")
@staff_route(RESERVATIONS_CONFIRM)
def confirm(reservation_id: uuid.UUID):
    return jsonify(confirm_reservation(get_session(), reservation_id))


@bp.delete("/reservations/<uuid:reservation_id>")
@staff_route(RESERVATIONS_CANCEL)
def cancel(reservation_id: uuid.UUID):
    return jsonify(cancel_reservation(get_session(), reservation_id))
