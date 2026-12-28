# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        auth.py
# @description Staff login and the current-user endpoint.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from flask import Blueprint, g, jsonify
from flask_jwt_extended import create_access_token
from sqlalchemy import select

from ..auth import TOKEN_TTL, staff_route
from ..db import get_session
from ..errors import ApiError
from ..models import User
from ..security import check_login_password
from ..validation import parse_login, read_json_object

bp = Blueprint("auth", __name__)


def _public_user(user: User) -> dict:
    return {"id": user.id, "email": user.email, "role": user.role}


@bp.post("/auth/login")
def login():
    email, password = parse_login(read_json_object())
    session = get_session()
    user = session.scalar(select(User).where(User.email == email))
    password_ok = check_login_password(user.password_hash if user else None, password)
    if user is None or not user.active or not password_ok:
        raise ApiError(401, "invalid_credentials", "E-mail ou senha inválidos.")
    token = create_access_token(identity=str(user.id), expires_delta=TOKEN_TTL)
    return jsonify({"access_token": token, "user": _public_user(user)})


@bp.get("/auth/me")
@staff_route()
def me():
    return jsonify({"user": _public_user(g.current_user)})
