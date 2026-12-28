# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        users.py
# @description Staff user management, including the lock that protects the last active admin.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .errors import ApiError
from .models import User
from .security import hash_password

EMAIL_UNIQUE = "uq_users_email"


def serialize_user(user: User) -> dict[str, Any]:
    return {"id": user.id, "email": user.email, "role": user.role, "active": user.active}


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).order_by(User.id)).all())


def create_user(session: Session, email: str, password: str, role: str) -> User:
    try:
        if session.scalar(select(User.id).where(User.email == email)) is not None:
            raise ApiError(409, "email_taken", "Já existe um usuário com este e-mail.")
        user = User(email=email, password_hash=hash_password(password), role=role, active=True)
        try:
            with session.begin_nested():
                session.add(user)
                session.flush()
        except IntegrityError as exc:
            if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == EMAIL_UNIQUE:
                raise ApiError(409, "email_taken", "Já existe um usuário com este e-mail.") from exc
            raise
        session.commit()
    except Exception:
        session.rollback()
        raise
    return user


def update_user(session: Session, user_id: int, changes: dict[str, Any]) -> User:
    """Locks every active admin (in id order) before deciding, so concurrent demotions serialize."""
    try:
        active_admins = session.scalars(
            select(User)
            .where(User.role == "admin", User.active.is_(True))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        user = session.get(User, user_id, populate_existing=True)
        if user is None:
            raise ApiError(404, "not_found", "Usuário não encontrado.")

        was_active_admin = user.role == "admin" and user.active
        new_role = changes.get("role", user.role)
        new_active = changes.get("active", user.active)
        keeps_admin = new_role == "admin" and new_active
        if was_active_admin and not keeps_admin and len(active_admins) <= 1:
            raise ApiError(
                409,
                "last_admin",
                "Não é possível remover o último administrador ativo.",
            )

        for field, value in changes.items():
            setattr(user, field, value)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return user
