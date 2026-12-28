#!/bin/sh
# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        entrypoint.sh
# @description Container start: migrations, idempotent seed, then gunicorn.
#
# Copyright (c) 2026 Leonardo Lima

set -eu

cd /app
alembic upgrade head
flask --app wsgi seed-users
exec gunicorn --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 30 --access-logfile - wsgi:app
