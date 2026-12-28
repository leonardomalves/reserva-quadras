# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        wsgi.py
# @description WSGI entry point used by gunicorn and the Flask CLI.
#
# Copyright (c) 2026 Leonardo Lima

from quadras import create_app

app = create_app()
