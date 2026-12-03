"""Async SQLAlchemy engine/session management and data-access helpers."""

from __future__ import annotations

import hashlib
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal, Protocol

from fastapi import Depends, Request
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db.models import (
    AnalysisJob,
    ApiUsageLedger,
    Approval,
    Base,
    BusinessContext,
    Document,
    DraftHistory,
    UserSession,
    utcnow,
)

ACTIVE_STATUSES = ("queued", "processing")
IP_LIMIT_MULTIPLIER = 3


class Settings(BaseSettings):
    """Application settings loaded from environment variables (never hard-coded secrets)."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # General
    ENV: Literal["development", "test", "production"] = "development"
    APP_NAME: str = "ExpertOS API"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:3000"

    # Database (Supabase PostgreSQL in prod; SQLite for local dev/tests)
    DATABASE_URL: str = "sqlite+aiosqlite:///./expertos_dev.db"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_POOLER_MODE: Literal["session", "transaction"] = "session"

    # Uploads
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024
    MAX_PDF_PAGES: int = 100

    # Private storage
    STORAGE_BACKEND: Literal["local", "supabase"] = "local"
    STORAGE_LOCAL_DIR: str = "./storage"
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""
    SUPABASE_BUCKET: str = "expertos-documents"

    # Auth (Clerk)
    CLERK_JWKS_URL: str = ""
    CLERK_ISSUER: str = ""
    CLERK_AUDIENCE: str = ""
    DEV_AUTH_BYPASS: bool = False
    MANAGER_ROLES: str = "manager,admin,org:admin"

    # Analysis pipeline
    ANALYSIS_PROVIDER: Literal["mock", "ai", "n8n"] = "mock"
    ANALYSIS_TIMEOUT_SECONDS: float = 120.0
    DEMO_FALLBACK_TO_MOCK: bool = False
    MOCK_DELAY_SECONDS: float = 0.0
    AI_FUNCTION_PATH: str = (
        "app.ai_pipeline.generate:generate_ai_response_from_pages"
    )
    STREAM_POLL_SECONDS: float = 0.25
    N8N_WEBHOOK_URL: str = ""

    # Webhooks
    WEBHOOK_HMAC_SECRET: str = ""
    WEBHOOK_TOLERANCE_SECONDS: int = 300

    # Crustdata (credit-conserving defaults)
    CRUSTDATA_ENABLED: bool = False
    CRUSTDATA_MODE: Literal["mock", "live"] = "mock"
    CRUSTDATA_API_KEY: str = ""
    CRUSTDATA_BASE_URL: str = "https://api.crustdata.com"
    CRUSTDATA_CACHE_TTL: int = 86400
    CRUSTDATA_NEGATIVE_CACHE_TTL: int = 3600
    CRUSTDATA_MAX_LIVE_CALLS: int = 2
    CRUSTDATA_TIMEOUT_SECONDS: float = 10.0

    # Abuse protection / retention
    RATE_LIMIT_PER_MINUTE: int = 30
    RETENTION_DAYS: int = 0

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def manager_roles(self) -> set[str]:
        return {r.strip() for r in self.MANAGER_ROLES.split(",") if r.strip()}

    @property
    def async_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://") :]
        return url

    @property
    def max_request_bytes(self) -> int:
        return self.MAX_UPLOAD_BYTES * 2 + 1024 * 1024

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if self.ENV == "production":
            problems: list[str] = []
            if self.DEV_AUTH_BYPASS:
                problems.append("DEV_AUTH_BYPASS must be false in production")
            if "*" in self.cors_origins or not self.cors_origins:
                problems.append(
                    "CORS_ORIGINS must be an explicit allowlist in production"
                )
            if not self.CLERK_JWKS_URL:
                problems.append("CLERK_JWKS_URL is required in production")
            if self.async_database_url.startswith("sqlite"):
                problems.append("DATABASE_URL must point to PostgreSQL in production")
            if problems:
                raise ValueError("; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


class AppError(Exception):
    """Domain/HTTP application error serialized in the standard safe error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.headers = headers or {}


class CircuitBreaker:
    """Fail fast after consecutive failures; probe again after reset_seconds."""

    def __init__(
        self, name: str, threshold: int = 5, reset_seconds: float = 30.0
    ) -> None:
        self.name = name
        self.threshold = threshold
        self.reset_seconds = reset_seconds
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        return time.monotonic() - self._opened_at < self.reset_seconds

    def before_call(self) -> None:
        if self.is_open:
            raise AppError(
                "UPSTREAM_UNAVAILABLE",
                f"{self.name} is temporarily unavailable. Please retry shortly.",
                503,
            )

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.threshold:
            self._opened_at = time.monotonic()


class StorageBackend(Protocol):
    async def save(self, key: str, data: bytes) -> None: ...
    async def load(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...
    async def healthy(self) -> bool: ...
    async def aclose(self) -> None: ...


@dataclass(frozen=True)
class AuthUser:
    user_id: str
    role: str | None = None

    @property
    def safe_id(self) -> str:
        return hashlib.sha256(self.user_id.encode()).hexdigest()[:16]


async def get_current_user(request: Request) -> AuthUser:
    settings: Settings = request.app.state.settings
    header = request.headers.get("authorization", "")
    if not header:
        if settings.DEV_AUTH_BYPASS and settings.ENV != "production":
            return AuthUser(
                user_id=request.headers.get("x-dev-user", "dev-user"),
                role=request.headers.get("x-dev-role"),
            )
        raise AppError(
            "UNAUTHORIZED",
            "Authentication required.",
            401,
            {"WWW-Authenticate": "Bearer"},
        )
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError(
            "UNAUTHORIZED",
            "Invalid credentials.",
            401,
            {"WWW-Authenticate": "Bearer"},
        )
    claims = await request.app.state.auth.verify(token)
    role = claims.get("role") or claims.get("org_role")
    return AuthUser(
        user_id=str(claims["sub"]), role=role if isinstance(role, str) else None
    )


async def require_manager(
    request: Request,
    user: AuthUser = Depends(get_current_user),  # noqa: B008
) -> AuthUser:
    if not user.role or user.role not in request.app.state.settings.manager_roles:
        raise AppError("FORBIDDEN", "Manager role required.", 403)
    return user


def rate_limit(scope: str) -> Any:
    """FastAPI dependency enforcing per-user and per-IP rate limits."""

    async def _dep(
        request: Request,
        user: AuthUser = Depends(get_current_user),  # noqa: B008
    ) -> None:
        limiter = request.app.state.limiter
        limiter.check(f"{scope}:user:{user.user_id}")
        ip = request.client.host if request.client else "unknown"
        limiter.check(f"{scope}:ip:{ip}", multiplier=IP_LIMIT_MULTIPLIER)

    return _dep


def as_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class Database:
    """Manages async SQLAlchemy engine, connection pooling and session lifecycle."""

    def __init__(
        self,
        database_url: str,
        *,
        pool_size: int = 5,
        max_overflow: int = 5,
        pooler_mode: str = "session",
    ) -> None:
        kwargs: dict[str, Any] = {"pool_pre_ping": True}
        if database_url.startswith("postgresql"):
            kwargs.update(pool_size=pool_size, max_overflow=max_overflow)
            if pooler_mode == "transaction":
                # Supabase transaction pooler (pgbouncer) does not support prepared statements.
                kwargs["connect_args"] = {"statement_cache_size": 0}
        self.engine: AsyncEngine = create_async_engine(database_url, **kwargs)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def ping(self) -> float:
        """Return database round-trip latency in milliseconds."""
        start = time.perf_counter()
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return round((time.perf_counter() - start) * 1000, 2)

    async def create_all_dev(self) -> None:
        """Create schema tables for local development or testing."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        """Close all pooled database connections."""
        await self.engine.dispose()


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async database session."""
    async with request.app.state.db.session_factory() as session:
        yield session


# ---------------- sessions ----------------


async def ensure_session(
    db: AsyncSession, user_id: str, session_id: uuid.UUID | None = None
) -> UserSession:
    if session_id is not None:
        existing = await get_session(db, user_id, session_id)
        if existing is not None:
            existing.last_active_at = utcnow()
            return existing
    row = UserSession(clerk_user_id=user_id)
    db.add(row)
    await db.flush()
    return row


async def get_session(
    db: AsyncSession, user_id: str, session_id: uuid.UUID
) -> UserSession | None:
    stmt = select(UserSession).where(
        UserSession.id == session_id, UserSession.clerk_user_id == user_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


# ---------------- documents ----------------


async def create_document(db: AsyncSession, **fields: Any) -> Document:
    doc = Document(**fields)
    db.add(doc)
    await db.flush()
    return doc


async def get_document(
    db: AsyncSession, user_id: str, doc_id: uuid.UUID
) -> Document | None:
    stmt = select(Document).where(Document.id == doc_id, Document.user_id == user_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_document_any(db: AsyncSession, doc_id: uuid.UUID) -> Document | None:
    return await db.get(Document, doc_id)


async def list_documents_for_session(
    db: AsyncSession, session_id: uuid.UUID
) -> list[Document]:
    stmt = (
        select(Document)
        .where(Document.session_id == session_id)
        .order_by(Document.created_at)
    )
    return list((await db.execute(stmt)).scalars())


async def delete_document_cascade(db: AsyncSession, doc: Document) -> None:
    """Remove a document and all jobs, drafts and approvals referencing it."""
    job_ids = list(
        (
            await db.execute(
                select(AnalysisJob.id).where(
                    (AnalysisJob.case_document_id == doc.id)
                    | (AnalysisJob.rulebook_document_id == doc.id)
                )
            )
        ).scalars()
    )
    if job_ids:
        await db.execute(delete(DraftHistory).where(DraftHistory.job_id.in_(job_ids)))
        await db.execute(delete(Approval).where(Approval.job_id.in_(job_ids)))
        await db.execute(delete(AnalysisJob).where(AnalysisJob.id.in_(job_ids)))
    await db.delete(doc)
    await db.flush()


# ---------------- jobs ----------------


def make_dedup_key(
    user_id: str, case_sha256: str, rulebook_sha256: str, domain: str
) -> str:
    """Compute a stable deduplication key for (user, case hash, rulebook hash, domain)."""
    raw = f"{user_id}|{case_sha256}|{rulebook_sha256}|{domain}"
    return hashlib.sha256(raw.encode()).hexdigest()


async def create_job(db: AsyncSession, **fields: Any) -> AnalysisJob:
    job = AnalysisJob(**fields)
    db.add(job)
    await db.flush()
    return job


async def get_job(
    db: AsyncSession, user_id: str, job_id: uuid.UUID
) -> AnalysisJob | None:
    stmt = select(AnalysisJob).where(
        AnalysisJob.id == job_id, AnalysisJob.user_id == user_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_job_any(db: AsyncSession, job_id: uuid.UUID) -> AnalysisJob | None:
    return await db.get(AnalysisJob, job_id)


async def find_job_by_idempotency(
    db: AsyncSession, user_id: str, key: str
) -> AnalysisJob | None:
    stmt = select(AnalysisJob).where(
        AnalysisJob.user_id == user_id, AnalysisJob.idempotency_key == key
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def find_reusable_job(
    db: AsyncSession, dedup_key: str, include_completed: bool = True
) -> AnalysisJob | None:
    statuses = list(ACTIVE_STATUSES) + (["completed"] if include_completed else [])
    stmt = select(AnalysisJob).where(
        AnalysisJob.dedup_key == dedup_key, AnalysisJob.status.in_(statuses)
    )
    if include_completed:
        # Never reuse a completed mock result as a real analysis: an earlier
        # mock/fallback job would otherwise block the real AI run for the same
        # uploads. Active jobs are still reused to avoid duplicate work.
        stmt = stmt.where(
            or_(
                AnalysisJob.status.in_(ACTIVE_STATUSES),
                func.coalesce(AnalysisJob.provider, "").notin_(
                    ("mock", "mock-fallback")
                ),
            )
        )
    stmt = stmt.order_by(AnalysisJob.created_at.desc()).limit(1)
    return (await db.execute(stmt)).scalar_one_or_none()


async def list_jobs(
    db: AsyncSession, user_id: str, limit: int, offset: int
) -> tuple[list[AnalysisJob], int]:
    base = select(AnalysisJob).where(AnalysisJob.user_id == user_id)
    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        await db.execute(
            base.order_by(AnalysisJob.created_at.desc()).limit(limit).offset(offset)
        )
    ).scalars()
    return list(rows), int(total)


async def list_jobs_for_session(
    db: AsyncSession, session_id: uuid.UUID
) -> list[AnalysisJob]:
    stmt = (
        select(AnalysisJob)
        .where(AnalysisJob.session_id == session_id)
        .order_by(AnalysisJob.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars())


async def sweep_stuck_jobs(db: AsyncSession, older_than_seconds: float) -> int:
    cutoff = utcnow() - timedelta(seconds=older_than_seconds)
    result = await db.execute(
        update(AnalysisJob)
        .where(AnalysisJob.status.in_(ACTIVE_STATUSES), AnalysisJob.updated_at < cutoff)
        .values(status="failed", error_code="JOB_INTERRUPTED", finished_at=utcnow())
    )
    return int(getattr(result, "rowcount", 0) or 0)


# ---------------- drafts ----------------


async def add_draft(
    db: AsyncSession,
    job_id: uuid.UUID,
    content: str,
    created_by: str,
    tone: str | None = None,
) -> DraftHistory:
    current = (
        await db.execute(
            select(func.coalesce(func.max(DraftHistory.version), 0)).where(
                DraftHistory.job_id == job_id
            )
        )
    ).scalar_one()
    draft = DraftHistory(
        job_id=job_id,
        version=int(current) + 1,
        content=content,
        created_by=created_by,
        tone=tone,
    )
    db.add(draft)
    await db.flush()
    return draft


async def list_drafts(db: AsyncSession, job_id: uuid.UUID) -> list[DraftHistory]:
    stmt = (
        select(DraftHistory)
        .where(DraftHistory.job_id == job_id)
        .order_by(DraftHistory.version)
    )
    return list((await db.execute(stmt)).scalars())


# ---------------- approvals ----------------


async def get_approval(db: AsyncSession, job_id: uuid.UUID) -> Approval | None:
    return (
        await db.execute(select(Approval).where(Approval.job_id == job_id))
    ).scalar_one_or_none()


async def create_approval(
    db: AsyncSession, job_id: uuid.UUID, reason: str, requested_by: str
) -> Approval:
    row = Approval(job_id=job_id, reason=reason, requested_by=requested_by)
    db.add(row)
    await db.flush()
    return row


async def list_pending_approvals(db: AsyncSession, limit: int = 100) -> list[Approval]:
    stmt = (
        select(Approval)
        .where(Approval.status == "pending")
        .order_by(Approval.created_at)
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars())


# ---------------- Crustdata cache + ledger ----------------


async def get_cached_context(
    db: AsyncSession, company_key: str, source: str
) -> BusinessContext | None:
    row = (
        await db.execute(
            select(BusinessContext).where(
                BusinessContext.company_key == company_key,
                BusinessContext.source == source,
            )
        )
    ).scalar_one_or_none()
    if row is None or as_utc(row.expires_at) <= utcnow():
        return None
    return row


async def put_cached_context(
    db: AsyncSession,
    company_key: str,
    source: str,
    found: bool,
    payload: dict[str, Any] | None,
    ttl_seconds: int,
) -> BusinessContext:
    row = (
        await db.execute(
            select(BusinessContext).where(
                BusinessContext.company_key == company_key,
                BusinessContext.source == source,
            )
        )
    ).scalar_one_or_none()
    now = utcnow()
    if row is None:
        row = BusinessContext(company_key=company_key, source=source, expires_at=now)
        db.add(row)
    row.found = found
    row.payload = payload
    row.fetched_at = now
    row.expires_at = now + timedelta(seconds=ttl_seconds)
    await db.flush()
    return row


async def get_ledger_count(
    db: AsyncSession, service: str, window: str = "lifetime"
) -> int:
    row = (
        await db.execute(
            select(ApiUsageLedger).where(
                ApiUsageLedger.service == service, ApiUsageLedger.window == window
            )
        )
    ).scalar_one_or_none()
    return row.calls_used if row else 0


async def increment_ledger(
    db: AsyncSession, service: str, window: str = "lifetime"
) -> int:
    row = (
        await db.execute(
            select(ApiUsageLedger).where(
                ApiUsageLedger.service == service, ApiUsageLedger.window == window
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = ApiUsageLedger(service=service, window=window, calls_used=0)
        db.add(row)
    row.calls_used += 1
    row.last_call_at = utcnow()
    await db.flush()
    return row.calls_used


# ---------------- retention ----------------


async def purge_expired(db: AsyncSession, retention_days: int) -> list[str]:
    """Delete documents (and dependents) older than retention_days; return storage keys."""
    if retention_days <= 0:
        return []
    cutoff = utcnow() - timedelta(days=retention_days)
    docs = list(
        (
            await db.execute(select(Document).where(Document.created_at < cutoff))
        ).scalars()
    )
    keys = [doc.storage_key for doc in docs]
    for doc in docs:
        await delete_document_cascade(db, doc)
    return keys
