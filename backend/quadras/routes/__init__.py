# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        __init__.py
# @description Registers every route blueprint of the API on the application.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from flask import Flask

from .auth import bp as auth_bp
from .public import bp as public_bp
from .staff import bp as staff_bp
from .users import bp as users_bp


def register_routes(app: Flask) -> None:
    for blueprint in (public_bp, auth_bp, staff_bp, users_bp):
        app.register_blueprint(blueprint)
