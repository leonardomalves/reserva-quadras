# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        seed.py
# @description Idempotent seed of the initial staff users from the SEED_* variables.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import os
from collections.abc import Mapping

import click
from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import User
from .security import hash_password
from .validation import PASSWORD_MIN, parse_email

SEED_VARIABLES = (
    "SEED_ADMIN_EMAIL",
    "SEED_ADMIN_PASSWORD",
    "SEED_ATTENDANT_EMAIL",
    "SEED_ATTENDANT_PASSWORD",
)


class SeedError(RuntimeError):
    """Invalid or missing seed configuration."""


def seed_entries_from_env(env: Mapping[str, str]) -> list[tuple[str, str, str]]:
    missing = [name for name in SEED_VARIABLES if not (env.get(name) or "").strip()]
    if missing:
        raise SeedError(f"Variáveis de seed ausentes: {', '.join(missing)}")
    entries = [
        ("SEED_ADMIN_EMAIL", "SEED_ADMIN_PASSWORD", "admin"),
        ("SEED_ATTENDANT_EMAIL", "SEED_ATTENDANT_PASSWORD", "atendente"),
    ]
    result: list[tuple[str, str, str]] = []
    for email_var, password_var, role in entries:
        email = parse_email(env[email_var])
        if email is None:
            raise SeedError(f"{email_var} não é um e-mail válido")
        password = env[password_var]
        if len(password) < PASSWORD_MIN:
            raise SeedError(f"{password_var} precisa ter {PASSWORD_MIN} ou mais caracteres")
        result.append((email, password, role))
    return result


def seed_users(session: Session, entries: list[tuple[str, str, str]]) -> list[str]:
    """Creates missing users and leaves existing ones untouched; returns one message per entry."""
    messages: list[str] = []
    for email, password, role in entries:
        if session.scalar(select(User.id).where(User.email == email)) is not None:
            messages.append(f"{email}: já existe")
            continue
        try:
            with session.begin_nested():
                session.add(
                    User(email=email, password_hash=hash_password(password), role=role, active=True)
                )
                session.flush()
            messages.append(f"{email}: criado ({role})")
        except IntegrityError:
            messages.append(f"{email}: já existe")
    session.commit()
    return messages


@click.command("seed-users")
def seed_users_command() -> None:
    """Creates the initial staff users from SEED_* variables (idempotent)."""
    try:
        entries = seed_entries_from_env(os.environ)
    except SeedError as exc:
        click.echo(str(exc), err=True)
        raise SystemExit(1) from exc
    session = current_app.extensions["db_session_factory"]()
    try:
        for message in seed_users(session, entries):
            click.echo(message)
    finally:
        session.close()
