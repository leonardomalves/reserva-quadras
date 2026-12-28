# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        conftest.py
# @description Pytest fixtures: real Postgres from TEST_DATABASE_URL, migrations, injectable clock and clean data.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from quadras import create_app
from quadras.config import Settings
from tests.helpers import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    ATTENDANT_EMAIL,
    ATTENDANT_PASSWORD,
    BACKEND_DIR,
    DEFAULT_INSTANT,
    JWT_KEY,
    FakeClock,
    criar_usuario,
    login,
)

CLOCK = FakeClock(DEFAULT_INSTANT)


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("TEST_DATABASE_URL não definida: os testes exigem PostgreSQL real.")
    if url == os.environ.get("DATABASE_URL", "").strip():
        raise RuntimeError("TEST_DATABASE_URL não pode ser igual a DATABASE_URL: os testes recriam o schema.")
    return url


@pytest.fixture(scope="session")
def migrated_engine(test_database_url: str) -> Iterator[Engine]:
    engine = create_engine(test_database_url, pool_size=10, max_overflow=20, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", test_database_url.replace("%", "%%"))
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def app(test_database_url: str, migrated_engine: Engine) -> Iterator[Any]:
    settings = Settings(database_url=test_database_url, jwt_secret_key=JWT_KEY, cookie_secure=False)
    application = create_app(settings, now_fn=CLOCK)
    yield application
    application.extensions["db_engine"].dispose()


@pytest.fixture
def clock() -> FakeClock:
    CLOCK.instant = DEFAULT_INSTANT
    return CLOCK


@pytest.fixture(autouse=True)
def dados_limpos(migrated_engine: Engine, clock: FakeClock) -> Iterator[None]:
    with migrated_engine.begin() as conn:
        conn.execute(text("TRUNCATE reservations, users RESTART IDENTITY"))
    yield


@pytest.fixture
def client(app: Any) -> Any:
    return app.test_client()


@pytest.fixture
def admin_token(app: Any) -> str:
    criar_usuario(app, ADMIN_EMAIL, ADMIN_PASSWORD, "admin")
    return login(app.test_client(), ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture
def atendente_token(app: Any) -> str:
    criar_usuario(app, ATTENDANT_EMAIL, ATTENDANT_PASSWORD, "atendente")
    return login(app.test_client(), ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
