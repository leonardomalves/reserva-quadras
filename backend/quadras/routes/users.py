# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        users.py
# @description Admin routes for staff users: list, create and change role or active flag.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from flask import Blueprint, jsonify

from ..auth import staff_route
from ..db import get_session
from ..errors import ApiError
from ..permissions import USERS_MANAGE
from ..users import create_user, list_users, serialize_user, update_user
from ..validation import parse_new_user, parse_user_changes, read_json_object

bp = Blueprint("users", __name__)


@bp.get("/users")
@staff_route(USERS_MANAGE)
def index():
    users = list_users(get_session())
    return jsonify({"users": [serialize_user(user) for user in users]})


@bp.post("/users")
@staff_route(USERS_MANAGE)
def create():
    email, password, role = parse_new_user(read_json_object())
    user = create_user(get_session(), email, password, role)
    return jsonify(serialize_user(user)), 201


@bp.patch("/users/<int:user_id>")
@staff_route(USERS_MANAGE)
def update(user_id: int):
    changes = parse_user_changes(read_json_object())
    user = update_user(get_session(), user_id, changes)
    return jsonify(serialize_user(user))
