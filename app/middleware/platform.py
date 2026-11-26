"""HTTP adapters for request telemetry, errors, and operational endpoints."""

import asyncio
import logging
import traceback
from collections.abc import Awaitable, Callable, Mapping
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from opentelemetry.trace import SpanKind, StatusCode
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.telemetry import Telemetry
from app.domain.errors import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    RateLimitError,
    ResourceNotFoundError,
    ValidationError,
)


class RequestTelemetryMiddleware:
    def __init__(self, app: ASGIApp, telemetry: Telemetry) -> None:
        self.app = app
        self.telemetry = telemetry

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        state = scope.setdefault("state", {})
        request_id = uuid4().hex
        state["request_id"] = request_id
        method = scope["method"]
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}:
            method = "OTHER"
        status = 500
        started = perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["x-request-id"] = request_id
            await send(message)

        with self.telemetry.tracer.start_as_current_span(
            method,
            kind=SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            trace_id = f"{span.get_span_context().trace_id:032x}"
            state["trace_id"] = trace_id
            try:
                await self.app(scope, receive, send_with_id)
            finally:
                route = getattr(scope.get("route"), "path", "unmatched")
                elapsed = perf_counter() - started
                span.update_name(f"{method} {route}")
                span.set_attribute("http.request.method", method)
                span.set_attribute("http.route", route)
                span.set_attribute("http.response.status_code", status)
                if status >= 500:
                    span.set_status(StatusCode.ERROR)
                self.telemetry.duration.labels(method, route, str(status)).observe(
                    elapsed
                )
                self.telemetry.log(
                    logging.INFO,
                    "http.request",
                    request_id=request_id,
                    trace_id=trace_id,
                    method=method,
                    route=route,
                    status=status,
                    duration_seconds=elapsed,
                )


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or uuid4().hex
    response_headers = dict(headers or {})
    response_headers["x-request-id"] = request_id
    return JSONResponse(
        status_code=status,
        headers=response_headers,
        content={
            "error": {"code": code, "message": message, "details": {}},
            "request_id": request_id,
        },
    )


def install_http_platform(
    app: FastAPI,
    telemetry: Telemetry,
    ready: Callable[[], Awaitable[bool]],
) -> None:
    """Called by the composition root before starting the application."""
    app.add_middleware(RequestTelemetryMiddleware, telemetry=telemetry)
    mappings: tuple[tuple[type[AppError], int], ...] = (
        (ResourceNotFoundError, 404),
        (ValidationError, 422),
        (AuthenticationError, 401),
        (AuthorizationError, 403),
        (ConflictError, 409),
        (RateLimitError, 429),
    )

    def log_failure(request: Request, exc: Exception, code: str) -> None:
        frames: list[str] = []
        current: BaseException | None = exc
        seen: set[int] = set()
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            frames.append(type(current).__name__)
            frames.extend(
                f"{frame.filename}:{frame.lineno} in {frame.name}"
                for frame in traceback.extract_tb(current.__traceback__)
            )
            current = current.__cause__ or (
                None if current.__suppress_context__ else current.__context__
            )
        telemetry.log(
            logging.ERROR,
            "http.failure",
            error_code=code,
            request_id=getattr(request.state, "request_id", ""),
            trace_id=getattr(request.state, "trace_id", ""),
            traceback="\n".join(frames),
        )

    @app.exception_handler(AppError)
    async def application_error(request: Request, exc: AppError) -> JSONResponse:
        for kind, status in mappings:
            if isinstance(exc, kind):
                headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
                return error_response(request, status, exc.code, exc.message, headers)
        return await unexpected_error(request, exc)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(request, 422, "VALIDATION_ERROR", "Invalid request.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code >= 500:
            return await unexpected_error(request, exc)
        code, message = {
            404: ("RESOURCE_NOT_FOUND", "The resource was not found."),
            405: ("METHOD_NOT_ALLOWED", "The method is not allowed."),
        }.get(exc.status_code, ("HTTP_ERROR", "The request could not be completed."))
        return error_response(request, exc.status_code, code, message, exc.headers)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        log_failure(request, exc, getattr(exc, "code", "INTERNAL_ERROR"))
        return error_response(request, 500, "INTERNAL_ERROR", "Internal server error.")

    @app.get("/health/ready", tags=["health"])
    async def readiness(request: Request) -> Response:
        if await ready():
            return JSONResponse({"status": "ok"})
        return error_response(request, 503, "NOT_READY", "Service is not ready.")

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        body = await asyncio.to_thread(generate_latest, telemetry.registry)
        return Response(body, headers={"content-type": CONTENT_TYPE_LATEST})
