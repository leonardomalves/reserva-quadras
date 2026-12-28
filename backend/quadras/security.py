# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        security.py
# @description Password hashing (Argon2) and a login check that costs the same time for unknown e-mails.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
# Used when the e-mail does not exist, so the response time does not reveal who has an account.
_DUMMY_HASH = _hasher.hash("verificacao-de-tempo-sem-usuario")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def check_login_password(password_hash: str | None, password: str) -> bool:
    """Always runs one Argon2 verification, even when there is no user."""
    matched = _matches(password_hash or _DUMMY_HASH, password)
    return password_hash is not None and matched
