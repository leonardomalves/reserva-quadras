# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        permissions.py
# @description Single role-to-permission map used by every staff route.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

ROLE_ADMIN = "admin"
ROLE_ATTENDANT = "atendente"
ROLES = (ROLE_ADMIN, ROLE_ATTENDANT)

RESERVATIONS_READ = "reservations:read"
RESERVATIONS_CONFIRM = "reservations:confirm"
RESERVATIONS_CANCEL = "reservations:cancel"
USERS_MANAGE = "users:manage"

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    ROLE_ADMIN: frozenset(
        {RESERVATIONS_READ, RESERVATIONS_CONFIRM, RESERVATIONS_CANCEL, USERS_MANAGE}
    ),
    ROLE_ATTENDANT: frozenset({RESERVATIONS_READ, RESERVATIONS_CONFIRM}),
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
