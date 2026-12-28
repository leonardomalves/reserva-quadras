# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        validation.py
# @description Request parsing and field validation; every failure is a 422 with the fields listed.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from typing import Any

from flask import request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from .clock import FIRST_HOUR, LAST_HOUR
from .errors import ApiError
from .permissions import ROLES

NAME_MAX = 80
PASSWORD_MIN = 8
INT4_MAX = 2**31 - 1
EMAIL_MAX = 254
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class ReservationRequest:
    court_id: int
    date: dt.date
    hour: int
    customer_name: str
    confirm_multiple: bool


def _invalid(fields: dict[str, str]) -> ApiError:
    return ApiError(422, "validation_error", "Dados inválidos.", {"fields": fields})


def read_json_object() -> dict[str, Any]:
    try:
        body = request.get_json(silent=False)
    except (BadRequest, UnsupportedMediaType) as exc:
        raise ApiError(400, "invalid_json", "Envie um corpo JSON válido.") from exc
    if not isinstance(body, dict):
        raise _invalid({"body": "Envie um objeto JSON."})
    return body


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_date(value: Any) -> dt.date | None:
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def parse_reservation(body: dict[str, Any], tomorrow: dt.date) -> ReservationRequest:
    fields: dict[str, str] = {}

    court_id = body.get("court_id")
    if not _is_int(court_id) or not 1 <= court_id <= INT4_MAX:
        fields["court_id"] = "Informe o número da quadra."

    day = parse_date(body.get("date"))
    if day is None:
        fields["date"] = "Use o formato AAAA-MM-DD."
    elif day != tomorrow:
        fields["date"] = "Só é possível reservar para amanhã."

    hour = body.get("hour")
    if not _is_int(hour) or not FIRST_HOUR <= hour <= LAST_HOUR:
        fields["hour"] = f"Escolha um horário de {FIRST_HOUR} a {LAST_HOUR}."

    raw_name = body.get("customer_name")
    name = raw_name.strip() if isinstance(raw_name, str) else None
    if name is None:
        fields["customer_name"] = "Informe o nome do cliente."
    elif not 1 <= len(name) <= NAME_MAX:
        fields["customer_name"] = f"O nome deve ter de 1 a {NAME_MAX} caracteres."
    elif "\x00" in name:
        fields["customer_name"] = "O nome tem um caractere inválido."

    confirm = body.get("confirm_multiple")
    if confirm is None:
        confirm = False
    elif not isinstance(confirm, bool):
        fields["confirm_multiple"] = "Use true ou false."

    if fields:
        raise _invalid(fields)
    return ReservationRequest(
        court_id=court_id,
        date=day,
        hour=hour,
        customer_name=name,
        confirm_multiple=confirm,
    )


def parse_query_date(raw: str | None, default: dt.date) -> dt.date:
    if raw is None:
        return default
    day = parse_date(raw)
    if day is None:
        raise _invalid({"date": "Use o formato AAAA-MM-DD."})
    return day


def parse_login(body: dict[str, Any]) -> tuple[str, str]:
    fields: dict[str, str] = {}
    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or not email.strip() or "\x00" in email:
        fields["email"] = "Informe o e-mail."
    if not isinstance(password, str) or not password:
        fields["password"] = "Informe a senha."
    if fields:
        raise _invalid(fields)
    return email.strip().lower(), password


def parse_email(value: Any) -> str | None:
    if not isinstance(value, str) or "\x00" in value:
        return None
    email = value.strip().lower()
    local, sep, domain = email.partition("@")
    if not sep or not local or "." not in domain or len(email) > EMAIL_MAX:
        return None
    return email


def parse_new_user(body: dict[str, Any]) -> tuple[str, str, str]:
    fields: dict[str, str] = {}
    email = parse_email(body.get("email"))
    if email is None:
        fields["email"] = "Informe um e-mail válido."
    password = body.get("password")
    if not isinstance(password, str) or len(password) < PASSWORD_MIN:
        fields["password"] = f"A senha precisa ter {PASSWORD_MIN} ou mais caracteres."
    role = body.get("role")
    if role not in ROLES:
        fields["role"] = "Papel inválido: use admin ou atendente."
    if fields:
        raise _invalid(fields)
    return email, password, role


def parse_user_changes(body: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, str] = {}
    changes: dict[str, Any] = {}
    if "role" in body:
        if body["role"] in ROLES:
            changes["role"] = body["role"]
        else:
            fields["role"] = "Papel inválido: use admin ou atendente."
    if "active" in body:
        if isinstance(body["active"], bool):
            changes["active"] = body["active"]
        else:
            fields["active"] = "Use true ou false."
    if not changes and not fields:
        fields["body"] = "Informe role ou active."
    if fields:
        raise _invalid(fields)
    return changes
