# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        config.py
# @description Environment configuration; fails at startup when a required value is missing.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off"})
MIN_JWT_KEY_LENGTH = 32


class ConfigError(RuntimeError):
    """Raised when the environment does not provide a valid configuration."""


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret_key: str
    cookie_secure: bool = True


def _required(env: Mapping[str, str], name: str) -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise ConfigError(f"Variável de ambiente obrigatória ausente: {name}")
    return value


def _cookie_secure(env: Mapping[str, str]) -> bool:
    raw = (env.get("COOKIE_SECURE") or "").strip().lower()
    if not raw:
        return True  # secure by default when unset
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    raise ConfigError("COOKIE_SECURE inválido: use true ou false")


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if env is None else env
    database_url = _required(source, "DATABASE_URL")
    if not database_url.startswith("postgresql"):
        raise ConfigError("DATABASE_URL deve apontar para um banco PostgreSQL")
    jwt_secret_key = _required(source, "JWT_SECRET_KEY")
    if len(jwt_secret_key) < MIN_JWT_KEY_LENGTH:
        raise ConfigError(f"JWT_SECRET_KEY deve ter ao menos {MIN_JWT_KEY_LENGTH} caracteres")
    return Settings(
        database_url=database_url,
        jwt_secret_key=jwt_secret_key,
        cookie_secure=_cookie_secure(source),
    )
