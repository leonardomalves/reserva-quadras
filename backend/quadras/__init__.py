# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        __init__.py
# @description Application factory of the reservation API.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from flask import Flask

from .auth import init_auth
from .client import set_client_cookie
from .clock import default_now_utc
from .config import Settings, load_settings
from .db import init_db
from .errors import register_error_handlers
from .routes import register_routes
from .seed import seed_users_command

__all__ = ["create_app"]

MAX_BODY_BYTES = 16 * 1024


def create_app(
    settings: Settings | None = None,
    now_fn: Callable[[], dt.datetime] | None = None,
) -> Flask:
    """Builds the app. Raises ConfigError when a required setting is missing.

    now_fn is the injectable UTC clock; the default reads the system time.
    """
    settings = settings if settings is not None else load_settings()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
    app.extensions["settings"] = settings
    app.extensions["now_fn"] = now_fn or default_now_utc
    init_db(app, settings.database_url)
    init_auth(app, settings.jwt_secret_key)
    register_error_handlers(app)
    app.after_request(set_client_cookie)
    register_routes(app)
    app.cli.add_command(seed_users_command)
    return app
