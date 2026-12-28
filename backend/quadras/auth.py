# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        auth.py
# @description JWT setup and the staff guard; the role is read from the database on every request.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Flask, g
from flask_jwt_extended import (
    JWTManager,
    get_jwt_identity,
    verify_jwt_in_request,
)

from .db import get_session
from .errors import ApiError, error_response
from .models import User
from .permissions import has_permission

TOKEN_TTL = dt.timedelta(minutes=60)


def init_auth(app: Flask, jwt_secret_key: str) -> None:
    app.config.update(
        JWT_SECRET_KEY=jwt_secret_key,
        JWT_TOKEN_LOCATION=["headers"],
        JWT_HEADER_TYPE="Bearer",
        JWT_ACCESS_TOKEN_EXPIRES=TOKEN_TTL,
    )
    jwt = JWTManager()
    jwt.init_app(app)

    @jwt.unauthorized_loader
    def _missing_token(_reason: str) -> Any:
        return _unauthorized()

    @jwt.invalid_token_loader
    def _invalid_token(_reason: str) -> Any:
        return _unauthorized()

    @jwt.expired_token_loader
    def _expired_token(_header: dict, _payload: dict) -> Any:
        return _unauthorized()


def _unauthorized() -> Any:
    return error_response(401, "unauthorized", "Sessão inválida ou ausente. Entre novamente.")


def _load_active_user(identity: str) -> User | None:
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    user = get_session().get(User, user_id)
    if user is None or not user.active:
        return None
    return user


def staff_route(permission: str | None = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Requires a valid token of an active user and, when given, the permission for the role in the database."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            verify_jwt_in_request()
            user = _load_active_user(get_jwt_identity())
            if user is None:
                return _unauthorized()
            if permission is not None and not has_permission(user.role, permission):
                raise ApiError(403, "forbidden", "Seu papel não tem permissão para esta ação.")
            g.current_user = user
            return view(*args, **kwargs)

        return wrapper

    return decorator
