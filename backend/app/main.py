"""FastAPI application factory: logging, error handling, auth/rate-limit helpers, storage and CORS."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import random
import re
import sys
import time
import uuid
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, TypeVar, cast

import httpx
import jwt
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from jwt import PyJWKClient
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.api.endpoints.analyze import JobRunner, build_provider
from app.api.router import api_router
from app.db.database import (
    AppError,
    CircuitBreaker,
    Database,
    Settings,
    StorageBackend,
    get_settings,
    purge_expired,
    sweep_stuck_jobs,
)
from app.services.crustdata import CrustdataService

_SENSITIVE_KEY = re.compile(
    r"(authorization|api[_-]?key|token|secret|password|service[_-]?key|signature|cookie)",
    re.IGNORECASE,
)
_REQ_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_seen_signatures: dict[str, float] = {}


# ---------------- Logging ----------------


def redact(value: Any) -> Any:
    """Recursively redact sensitive dictionary keys before logging."""
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if _SENSITIVE_KEY.search(str(k)) else redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        ctx = getattr(record, "ctx", None)
        if isinstance(ctx, dict):
            payload.update(redact(ctx))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output without leaking httpx URLs."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    logging.getLogger("httpx").setLevel(logging.WARNING)


# ---------------- Error Envelope ----------------


def error_body(
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Build the consistent API error envelope."""
    body: dict[str, Any] = {
        "error": {"code": code, "message": message, "request_id": request_id}
    }
    if details:
        body["error"]["details"] = details
    return body


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or uuid.uuid4().hex


def install_error_handlers(app: FastAPI) -> None:
    """Register global exception handlers that never leak stack traces."""
    error_logger = logging.getLogger("expertos.errors")

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message, _request_id(request)),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "issue": str(err.get("type", "invalid")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_body(
                "VALIDATION_ERROR",
                "Request validation failed.",
                _request_id(request),
                details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(
                code, "Request could not be completed.", _request_id(request)
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        error_logger.error(
            "unhandled_exception",
            exc_info=exc,
            extra={
                "ctx": {"request_id": _request_id(request), "path": request.url.path}
            },
        )
        return JSONResponse(
            status_code=500,
            content=error_body(
                "INTERNAL_ERROR", "An unexpected error occurred.", _request_id(request)
            ),
        )


# ---------------- Middleware ----------------


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, enforce request-size limits, add security headers and log requests."""

    def __init__(self, app: Any, max_request_bytes: int) -> None:
        super().__init__(app)
        self.max_request_bytes = max_request_bytes
        self.access_logger = logging.getLogger("expertos.access")

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if _REQ_ID_RE.match(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()

        content_length = request.headers.get("content-length")
        if (
            content_length
            and content_length.isdigit()
            and int(content_length) > self.max_request_bytes
        ):
            response: Response = JSONResponse(
                status_code=413,
                content=error_body(
                    "REQUEST_TOO_LARGE", "Request body is too large.", request_id
                ),
            )
        else:
            response = await call_next(request)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = f"app;dur={elapsed_ms}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers.setdefault("Cache-Control", "no-store")
        self.access_logger.info(
            "request",
            extra={
                "ctx": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": elapsed_ms,
                }
            },
        )
        return response


# ---------------- Resilience ----------------


T = TypeVar("T")


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base_delay: float = 0.2,
    max_delay: float = 2.0,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
) -> T:
    """Exponential backoff with jitter for idempotent operations only."""
    last: BaseException | None = None
    for attempt in range(attempts):
        try:
            return await fn()
        except retry_on as exc:
            last = exc
            if attempt == attempts - 1:
                break
            delay = random.uniform(0, min(max_delay, base_delay * (2**attempt)))
            await asyncio.sleep(delay)
    if last is None:
        raise RuntimeError("retry_async exhausted without exception")
    raise last


# ---------------- Auth, Rate Limiting & HMAC ----------------


class Authenticator:
    """Verify Clerk JWTs (RS256 via JWKS): signature, expiry, issuer, audience."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._jwks = (
            PyJWKClient(settings.CLERK_JWKS_URL, cache_keys=True)
            if settings.CLERK_JWKS_URL
            else None
        )

    async def _signing_key(self, token: str) -> Any:
        if self._jwks is None:
            raise AppError(
                "AUTH_NOT_CONFIGURED", "Authentication is not configured.", 503
            )
        return (await asyncio.to_thread(self._jwks.get_signing_key_from_jwt, token)).key

    async def verify(self, token: str) -> dict[str, Any]:
        try:
            key = await self._signing_key(token)
            options: dict[str, Any] = {
                "require": ["exp", "sub"],
                "verify_aud": bool(self.settings.CLERK_AUDIENCE),
            }
            return jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.settings.CLERK_ISSUER or None,
                audience=self.settings.CLERK_AUDIENCE or None,
                options=cast(Any, options),
            )
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                "UNAUTHORIZED", "Invalid or expired credentials.", 401
            ) from exc


class RateLimiter:
    """Per-process sliding-window rate limiter."""

    _SWEEP_EVERY = 500

    def __init__(self, limit_per_minute: int) -> None:
        self.limit = limit_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._calls = 0

    def check(self, key: str, multiplier: int = 1) -> None:
        if self.limit <= 0:
            return
        now = time.monotonic()
        self._calls += 1
        if self._calls % self._SWEEP_EVERY == 0:
            self._sweep(now)
        hits = self._hits[key]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.limit * multiplier:
            retry = max(1, int(60 - (now - hits[0])))
            raise AppError(
                "RATE_LIMITED", "Too many requests.", 429, {"Retry-After": str(retry)}
            )
        hits.append(now)

    def _sweep(self, now: float) -> None:
        for key in [k for k, h in self._hits.items() if not h or now - h[-1] > 60]:
            del self._hits[key]


def compute_signature(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(
        secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()


async def require_signed_request(request: Request) -> bytes:
    """Verify X-Timestamp + X-Signature HMAC-SHA256 with replay protection."""
    settings: Settings = request.app.state.settings
    if not settings.WEBHOOK_HMAC_SECRET:
        raise AppError(
            "WEBHOOK_NOT_CONFIGURED", "Webhook verification is not configured.", 503
        )
    timestamp = request.headers.get("x-timestamp", "")
    signature = request.headers.get("x-signature", "").removeprefix("sha256=")
    if not timestamp.isdigit() or not signature:
        raise AppError("INVALID_SIGNATURE", "Missing or malformed signature.", 401)
    if abs(time.time() - int(timestamp)) > settings.WEBHOOK_TOLERANCE_SECONDS:
        raise AppError("INVALID_SIGNATURE", "Request timestamp outside tolerance.", 401)
    body = await request.body()
    expected = compute_signature(settings.WEBHOOK_HMAC_SECRET, timestamp, body)
    if not hmac.compare_digest(expected, signature):
        raise AppError("INVALID_SIGNATURE", "Signature mismatch.", 401)
    now = time.time()
    for sig in [s for s, exp in _seen_signatures.items() if exp < now]:
        _seen_signatures.pop(sig, None)
    if signature in _seen_signatures:
        raise AppError("REPLAYED_REQUEST", "Duplicate request rejected.", 409)
    _seen_signatures[signature] = now + settings.WEBHOOK_TOLERANCE_SECONDS
    return body


# ---------------- Private Storage ----------------


class LocalStorage:
    """Filesystem storage for local development with strict path confinement."""

    def __init__(self, base_dir: str) -> None:
        self.base = Path(base_dir).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.base / key).resolve()
        if self.base not in p.parents:
            raise AppError("INVALID_STORAGE_KEY", "Invalid storage key.", 400)
        return p

    async def save(self, key: str, data: bytes) -> None:
        p = self._path(key)

        def _write() -> None:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

        await asyncio.to_thread(_write)

    async def load(self, key: str) -> bytes:
        p = self._path(key)
        try:
            return await asyncio.to_thread(p.read_bytes)
        except FileNotFoundError as exc:
            raise AppError("FILE_MISSING", "Stored file is missing.", 404) from exc

    async def delete(self, key: str) -> None:
        p = self._path(key)
        await asyncio.to_thread(lambda: p.unlink(missing_ok=True))

    async def healthy(self) -> bool:
        return await asyncio.to_thread(self.base.is_dir)

    async def aclose(self) -> None:
        return None


class SupabaseStorage:
    """Private Supabase Storage REST API client using server-side service key."""

    def __init__(
        self, settings: Settings, client: httpx.AsyncClient | None = None
    ) -> None:
        if not (settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY):
            raise ValueError(
                "SUPABASE_URL and SUPABASE_SERVICE_KEY are required for supabase storage"
            )
        self.base = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{settings.SUPABASE_BUCKET}"
        self._headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_KEY,
        }
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0)
        )
        self._breaker = CircuitBreaker("Supabase Storage")

    async def _request(self, method: str, key: str, **kwargs: Any) -> httpx.Response:
        self._breaker.before_call()
        headers = {**self._headers, **kwargs.pop("headers", {})}
        try:
            resp = await self._client.request(
                method, f"{self.base}/{key}", headers=headers, **kwargs
            )
        except httpx.HTTPError as exc:
            self._breaker.record_failure()
            raise AppError(
                "STORAGE_UNAVAILABLE", "File storage is unavailable.", 502
            ) from exc
        if resp.status_code >= 500:
            self._breaker.record_failure()
            raise AppError("STORAGE_UNAVAILABLE", "File storage is unavailable.", 502)
        self._breaker.record_success()
        return resp

    async def save(self, key: str, data: bytes) -> None:
        resp = await self._request(
            "POST",
            key,
            content=data,
            headers={"Content-Type": "application/pdf", "x-upsert": "false"},
        )
        if resp.status_code >= 400:
            raise AppError("STORAGE_ERROR", "Could not store the file.", 502)

    async def load(self, key: str) -> bytes:
        resp = await retry_async(
            lambda: self._request("GET", key), attempts=3, retry_on=(AppError,)
        )
        if resp.status_code == 404:
            raise AppError("FILE_MISSING", "Stored file is missing.", 404)
        if resp.status_code >= 400:
            raise AppError("STORAGE_ERROR", "Could not read the file.", 502)
        return resp.content

    async def delete(self, key: str) -> None:
        await retry_async(
            lambda: self._request("DELETE", key), attempts=3, retry_on=(AppError,)
        )

    async def healthy(self) -> bool:
        return not self._breaker.is_open

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()


def build_storage(settings: Settings) -> StorageBackend:
    if settings.STORAGE_BACKEND == "supabase":
        return SupabaseStorage(settings)
    return LocalStorage(settings.STORAGE_LOCAL_DIR)


# ---------------- App Factory ----------------

logger = logging.getLogger("expertos")


def create_app(
    settings: Settings | None = None, *, auto_create_tables: bool = False
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved = settings or get_settings()
    configure_logging(resolved.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        db = Database(
            resolved.async_database_url,
            pool_size=resolved.DB_POOL_SIZE,
            max_overflow=resolved.DB_MAX_OVERFLOW,
            pooler_mode=resolved.DB_POOLER_MODE,
        )
        storage = build_storage(resolved)
        application.state.db = db
        application.state.storage = storage
        application.state.auth = Authenticator(resolved)
        application.state.limiter = RateLimiter(resolved.RATE_LIMIT_PER_MINUTE)
        application.state.crustdata = CrustdataService(resolved)
        application.state.runner = JobRunner(
            db, storage, build_provider(resolved), resolved
        )
        if auto_create_tables or resolved.ENV in ("development", "test"):
            await db.create_all_dev()
        try:
            async with db.session_factory() as session:
                swept = await sweep_stuck_jobs(
                    session, resolved.ANALYSIS_TIMEOUT_SECONDS + 30
                )
                expired_keys = await purge_expired(session, resolved.RETENTION_DAYS)
                await session.commit()
            for key in expired_keys:
                await storage.delete(key)
            if swept:
                logger.warning("swept_stuck_jobs", extra={"ctx": {"count": swept}})
        except Exception:
            logger.exception("startup_maintenance_failed")
        if resolved.ANALYSIS_PROVIDER == "ai":
            try:
                from app.ai_pipeline.llm import describe_provider

                logger.info(
                    "ai_provider_ready",
                    extra={
                        "ctx": {
                            "llm": describe_provider(),
                            "function": resolved.AI_FUNCTION_PATH,
                        }
                    },
                )
            except Exception as exc:
                logger.error(
                    "ai_provider_not_ready",
                    extra={
                        "ctx": {
                            "reason": str(exc)[:300],
                            "function": resolved.AI_FUNCTION_PATH,
                        }
                    },
                )
        logger.info(
            "startup_complete",
            extra={
                "ctx": {
                    "env": resolved.ENV,
                    "provider": resolved.ANALYSIS_PROVIDER,
                    "fallback_to_mock": resolved.DEMO_FALLBACK_TO_MOCK,
                }
            },
        )
        yield
        await application.state.runner.shutdown()
        await application.state.crustdata.aclose()
        await storage.aclose()
        await db.dispose()
        logger.info("shutdown_complete")

    application = FastAPI(
        title=resolved.APP_NAME,
        version="1.0.0",
        description="ExpertOS backend: upload, analysis, history and business enrichment.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    application.state.settings = resolved
    install_error_handlers(application)
    application.add_middleware(
        RequestContextMiddleware, max_request_bytes=resolved.max_request_bytes
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Request-ID",
            "x-dev-user",
            "x-dev-role",
        ],
        expose_headers=["X-Request-ID", "Server-Timing"],
    )
    application.include_router(api_router)
    return application


app = create_app()
