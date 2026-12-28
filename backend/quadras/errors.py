# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        errors.py
# @description API error type and handlers that always answer in the contract error format.
#
# Copyright (c) 2026 Leonardo Lima

from __future__ import annotations

from typing import Any

from flask import Flask, Response, current_app, jsonify
from werkzeug.exceptions import HTTPException

GENERIC_HTTP_ERRORS = {
    400: ("bad_request", "Requisição inválida."),
    404: ("not_found", "Recurso não encontrado."),
    405: ("method_not_allowed", "Método não permitido para este recurso."),
    413: ("payload_too_large", "Corpo da requisição grande demais."),
    415: ("unsupported_media_type", "Tipo de conteúdo não suportado."),
}


class ApiError(Exception):
    """Expected failure that maps to a contract error response."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}


def error_response(
    status: int, code: str, message: str, details: dict[str, Any] | None = None
) -> tuple[Response, int]:
    body = {"error": {"code": code, "message": message, "details": details or {}}}
    return jsonify(body), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def _handle_api_error(exc: ApiError) -> tuple[Response, int]:
        return error_response(exc.status, exc.code, exc.message, exc.details)

    @app.errorhandler(HTTPException)
    def _handle_http_error(exc: HTTPException) -> tuple[Response, int]:
        status = exc.code or 500
        code, message = GENERIC_HTTP_ERRORS.get(status, ("http_error", "Erro na requisição."))
        return error_response(status, code, message)

    @app.errorhandler(Exception)
    def _handle_unexpected(exc: Exception) -> tuple[Response, int]:
        current_app.logger.exception("Erro interno não tratado", exc_info=exc)
        return error_response(500, "internal_error", "Erro interno. Tente novamente.")
