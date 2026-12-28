# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        client.py
# @description Anonymous client identity: the client_id cookie (RN8), issued when missing or invalid.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import uuid

from flask import Response, current_app, g, request

COOKIE_NAME = "client_id"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365
_PENDING_KEY = "client_id_cookie_pending"


def _cookie_uuid() -> uuid.UUID | None:
    raw = request.cookies.get(COOKIE_NAME)
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


def ensure_client_id() -> uuid.UUID:
    """Returns the client id from the cookie, or a new one that is set on the response."""
    if "client_id" not in g:
        current = _cookie_uuid()
        if current is None:
            current = uuid.uuid4()
            g.setdefault(_PENDING_KEY, current)
        g.client_id = current
    return g.client_id


def set_client_cookie(response: Response) -> Response:
    pending = g.pop(_PENDING_KEY, None)
    if pending is not None:
        response.set_cookie(
            COOKIE_NAME,
            str(pending),
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            samesite="Lax",
            secure=current_app.extensions["settings"].cookie_secure,
            path="/",
        )
    return response
