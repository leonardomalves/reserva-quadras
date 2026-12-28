# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        clock.py
# @description Business calendar rules (Sao Paulo day, slot grid, TTL) and an injectable UTC clock.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from flask import current_app

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
RESERVATION_TTL = dt.timedelta(minutes=10)
FIRST_HOUR = 8
LAST_HOUR = 21
HOURS = tuple(range(FIRST_HOUR, LAST_HOUR + 1))


def default_now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def now_utc() -> dt.datetime:
    """Current instant, read from the clock injected into the app (tests replace it)."""
    return current_app.extensions["now_fn"]()


def sao_paulo_today(instant: dt.datetime) -> dt.date:
    if instant.tzinfo is None:
        raise ValueError("O relógio deve devolver um instante com fuso horário.")
    return instant.astimezone(SAO_PAULO).date()


def tomorrow(instant: dt.datetime) -> dt.date:
    return sao_paulo_today(instant) + dt.timedelta(days=1)


def iso_utc(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
