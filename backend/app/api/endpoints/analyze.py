"""Analysis contract, providers, job runner and analysis/history/draft/approval endpoints."""

from __future__ import annotations

import asyncio
import importlib
import inspect
import io
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal, Protocol, cast

import httpx
from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from pypdf import PdfReader
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.endpoints.upload import DocumentMeta, Domain, document_meta
from app.db import database as repo
from app.db.database import (
    AppError,
    AuthUser,
    Database,
    Settings,
    StorageBackend,
    get_current_user,
    get_db,
    rate_limit,
    require_manager,
)
from app.db.models import AnalysisJob, utcnow

logger = logging.getLogger("expertos.analyze")
router = APIRouter(tags=["analysis"])

JobStatus = Literal["queued", "processing", "completed", "failed", "cancelled"]


# ---------------- Mandatory 5-Key JSON Contract ----------------


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(ge=1)
    text: str = Field(min_length=1)


class AnalysisResult(BaseModel):
    """Exact 5-key JSON contract required by Frontend, n8n and AI layers."""

    model_config = ConfigDict(extra="forbid")

    domain: Domain
    draft_letter: str = Field(min_length=1)
    citations: list[Citation]
    checklist: list[Annotated[str, Field(min_length=1)]]
    risk_check: str

    @field_validator("checklist")
    @classmethod
    def _non_empty_items(cls, v: list[str]) -> list[str]:
        if any(not item.strip() for item in v):
            raise ValueError("checklist items must be non-empty strings")
        return v


class ContractViolation(Exception):
    """Raised when AI/n8n output fails mandatory JSON contract validation."""

    def __init__(self, fields: list[str]) -> None:
        super().__init__("AI response violated the JSON contract")
        self.fields = fields


def validate_result(
    raw: Any, *, expected_domain: str, max_page: int | None = None
) -> AnalysisResult:
    """Validate raw provider output against the 5-key contract, domain and page bounds."""
    try:
        result = AnalysisResult.model_validate(raw)
    except ValidationError as exc:
        raise ContractViolation(
            [".".join(str(p) for p in err["loc"]) for err in exc.errors()]
        ) from exc
    if result.domain != expected_domain:
        raise ContractViolation(["domain"])
    if max_page is not None and any(c.page > max_page for c in result.citations):
        raise ContractViolation(["citations.page"])
    return result


# ---------------- API Schemas ----------------


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: Domain
    rulebook_document_id: uuid.UUID
    case_document_id: uuid.UUID
    force: bool = False


class JobError(BaseModel):
    code: str
    message: str


class Timings(BaseModel):
    ttfb_ms: float | None = None
    total_ms: float | None = None


class JobResponse(BaseModel):
    job_id: uuid.UUID
    status: JobStatus
    domain: Domain
    provider: str
    result: AnalysisResult | None = None
    error: JobError | None = None
    timings: Timings = Timings()
    escalated: bool = False
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class JobSummary(BaseModel):
    job_id: uuid.UUID
    status: JobStatus
    domain: Domain
    created_at: datetime
    finished_at: datetime | None = None


class HistoryResponse(BaseModel):
    items: list[JobSummary]
    total: int
    limit: int
    offset: int


class SessionResponse(BaseModel):
    session_id: uuid.UUID
    created_at: datetime
    last_active_at: datetime
    documents: list[DocumentMeta]
    jobs: list[JobSummary]


class DraftCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=50_000)
    tone: str | None = Field(default=None, max_length=32)


class DraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    tone: str | None
    content: str
    created_by: str
    created_at: datetime


class RewriteToneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tone: str = Field(min_length=1, max_length=32)
    current_text: str = Field(min_length=1, max_length=20_000)


class RewriteToneResponse(BaseModel):
    tone: str
    text: str


class EscalateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=500)


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    note: str | None = Field(default=None, max_length=500)


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: uuid.UUID
    status: Literal["pending", "approved", "rejected"]
    reason: str
    requested_by: str
    approved_by: str | None = None
    note: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


# ---------------- Analysis Providers & Runner ----------------


class ProviderError(Exception):
    """Provider executed and failed."""


class ProviderUnavailable(Exception):
    """Provider cannot run (missing teammate module / unconfirmed interface)."""


@dataclass(frozen=True)
class AnalysisInput:
    job_id: str
    domain: str
    rulebook_pdf: bytes
    case_pdf: bytes
    rulebook_filename: str
    case_filename: str
    rulebook_pages: int
    case_pages: int
    business_context: dict[str, Any] | None = None


class AnalysisProvider(Protocol):
    name: str

    async def analyze(self, inp: AnalysisInput) -> Any: ...


_MOCK_TEMPLATES: dict[str, dict[str, Any]] = {
    "medical": {
        "draft_letter": (
            "[MOCK OUTPUT - NOT REAL AI ANALYSIS]\n\n"
            "Dear Insurance Company,\n\nI am writing to formally appeal the denial of the above "
            "claim. Section 4b of the policy covers medically necessary procedures when "
            "supported by physician documentation, which is attached.\n\nSincerely,\n[Name]"
        ),
        "citation_text": "Section 4b states that medically necessary procedures are covered.",
        "checklist": ["Attach doctor note", "Sign here"],
        "risk_check": "The adjuster might reject this because the physician note is undated.",
    },
    "tax": {
        "draft_letter": (
            "[MOCK OUTPUT - NOT REAL AI ANALYSIS]\n\n"
            "Dear Internal Revenue Service,\n\nI am responding to the notice regarding the "
            "balance due. The enclosed records support the figures reported on the return.\n\n"
            "Sincerely,\n[Name]"
        ),
        "citation_text": "The notice states that the amount due is based on unreported income.",
        "checklist": [
            "Attach supporting W-2 and 1099 forms",
            "Sign and date the response",
        ],
        "risk_check": "The auditor might reject this because the supporting forms are incomplete.",
    },
    "tech": {
        "draft_letter": (
            "[MOCK OUTPUT - NOT REAL AI ANALYSIS]\n\n"
            "Hello,\n\nThank you for contacting support. Based on the service agreement, the "
            "reported outage qualifies for a service credit. The steps below resolve the issue."
            "\n\nRegards,\n[Agent]"
        ),
        "citation_text": "The SLA states that outages over four hours qualify for a service credit.",
        "checklist": ["Collect error logs", "Confirm SLA tier with the customer"],
        "risk_check": "The customer might escalate because the SLA tier is not confirmed.",
    },
}


class MockProvider:
    """Deterministic mock provider clearly marked as mock output."""

    name = "mock"

    def __init__(self, delay_seconds: float = 0.0) -> None:
        self.delay = delay_seconds

    async def analyze(self, inp: AnalysisInput) -> Any:
        if self.delay:
            await asyncio.sleep(self.delay)
        tpl = _MOCK_TEMPLATES[inp.domain]
        page = max(1, min(4, inp.rulebook_pages))
        return {
            "domain": inp.domain,
            "draft_letter": tpl["draft_letter"],
            "citations": [{"page": page, "text": tpl["citation_text"]}],
            "checklist": list(tpl["checklist"]),
            "risk_check": tpl["risk_check"],
        }


class AIProvider:
    """Adapter for Member 4's generation entry point.

    By default it extracts page text from both PDFs and calls
    ``generate_ai_response_from_pages`` (an LLM-only, document-grounded path),
    so the demo needs only an LLM API key. Set ``AI_FUNCTION_PATH`` to
    ``app.ai_pipeline.generate:generate_ai_response`` to use the optional
    Pinecone RAG path instead.
    """

    name = "ai"

    def __init__(self, function_path: str) -> None:
        self.function_path = function_path

    def _load(self) -> Any:
        module_name, _, func_name = self.function_path.partition(":")
        try:
            module = importlib.import_module(module_name)
            return getattr(module, func_name)
        except Exception as exc:  # missing deps, missing API key, bad path
            raise ProviderUnavailable(
                f"AI function {self.function_path} is not available (Member 4)."
            ) from exc

    @staticmethod
    def _pages(
        pdf_bytes: bytes, source: str, max_chars: int = 30_000
    ) -> list[dict[str, Any]]:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages: list[dict[str, Any]] = []
        used = 0
        for number, page in enumerate(reader.pages, start=1):
            if used >= max_chars:
                break
            try:
                text = (page.extract_text() or "").strip()
            except Exception:  # noqa: BLE001 - a single bad page must not abort
                text = ""
            if not text:
                continue
            remaining = max_chars - used
            if len(text) > remaining:
                text = text[:remaining]
            pages.append({"page": number, "text": text, "source": source})
            used += len(text)
        return pages

    def _prepare(self, inp: AnalysisInput) -> tuple[list[dict[str, Any]], str]:
        """Extract page text from both PDFs and build the case query (sync)."""
        rulebook_pages = self._pages(inp.rulebook_pdf, "Rulebook")
        case_pages = self._pages(inp.case_pdf, "Case file")
        pages = rulebook_pages + case_pages
        if not pages:
            raise ProviderError("No readable text was found in the uploaded PDFs.")

        query = "\n".join(page["text"] for page in case_pages).strip()
        query = query or "Analyze the attached case documents and draft a response."
        return pages, query[:6000]

    @staticmethod
    def _normalize(raw: Any) -> dict[str, Any]:
        """Coerce provider output into the backend's strict 5-key contract."""
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ProviderError("AI function returned non-JSON text.") from exc
        if hasattr(raw, "model_dump"):
            raw = raw.model_dump()
        if not isinstance(raw, dict):
            raise ProviderError("AI function returned an unexpected payload.")

        citations: list[dict[str, Any]] = []
        for item in raw.get("citations") or []:
            if not isinstance(item, dict):
                continue
            page, text = item.get("page"), item.get("text")
            # The backend citation contract is exactly {page>=1, text}; drop
            # webpage citations (page=None) and the extra source_url field.
            if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                continue
            if not isinstance(text, str) or not text.strip():
                continue
            citations.append({"page": page, "text": text})
        normalized = dict(raw)
        normalized["citations"] = citations
        return normalized

    async def analyze(self, inp: AnalysisInput) -> Any:
        fn = self._load()
        try:
            pages, query = await asyncio.to_thread(self._prepare, inp)
        except ProviderError:
            raise
        except Exception as exc:  # unreadable/corrupt PDFs
            raise ProviderUnavailable(
                "The AI pipeline could not read the uploaded PDFs."
            ) from exc

        kwargs = {
            "pages": pages,
            "domain": inp.domain,
            "user_query": query,
        }
        try:
            if inspect.iscoroutinefunction(fn):
                raw = await fn(**kwargs)
            else:
                raw = await asyncio.to_thread(fn, **kwargs)
        except TypeError as exc:
            raise ProviderUnavailable(
                "AI function signature does not match the adapter."
            ) from exc
        except Exception as exc:
            raise ProviderError("AI function raised an error.") from exc
        return self._normalize(raw)


class N8nProvider:
    """Adapter for Member 2's n8n orchestrator (sends extracted PDF text, not raw bytes)."""

    name = "n8n"

    def __init__(self, webhook_url: str, timeout_seconds: float) -> None:
        self.webhook_url = webhook_url
        self.timeout = timeout_seconds

    @staticmethod
    def _extract_text(pdf_bytes: bytes) -> str:
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise ProviderError("Could not extract text from the PDF.") from exc

    async def analyze(self, inp: AnalysisInput) -> Any:
        if not self.webhook_url:
            raise ProviderUnavailable(
                "n8n webhook URL is not configured (N8N_WEBHOOK_URL)."
            )
        rulebook_text = await asyncio.to_thread(self._extract_text, inp.rulebook_pdf)
        case_text = await asyncio.to_thread(self._extract_text, inp.case_pdf)
        payload = {
            "body": {
                "domain": inp.domain,
                "rulebook_text": rulebook_text,
                "case_text": case_text,
            }
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self.webhook_url, json=payload)
                resp.raise_for_status()
                raw = resp.json()
        except httpx.TimeoutException as exc:
            raise TimeoutError("n8n webhook timed out.") from exc
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise ProviderError("n8n webhook call failed.") from exc
        if isinstance(raw, list):
            if len(raw) != 1:
                raise ProviderError("n8n returned an unexpected response shape.")
            raw = raw[0]
        return raw


def build_provider(settings: Settings) -> AnalysisProvider:
    if settings.ANALYSIS_PROVIDER == "ai":
        return AIProvider(settings.AI_FUNCTION_PATH)
    if settings.ANALYSIS_PROVIDER == "n8n":
        return N8nProvider(settings.N8N_WEBHOOK_URL, settings.ANALYSIS_TIMEOUT_SECONDS)
    return MockProvider(settings.MOCK_DELAY_SECONDS)


SAFE_MESSAGES = {
    "AI_TIMEOUT": "The analysis took too long. Please try again.",
    "PROVIDER_UNAVAILABLE": "The analysis service is not available right now.",
    "PROVIDER_ERROR": "The analysis service failed. Please try again.",
    "INVALID_AI_RESPONSE": "The analysis returned an invalid response and was rejected.",
    "FILE_MISSING": "A source document could not be loaded.",
    "INTERNAL_ERROR": "An unexpected error occurred during analysis.",
    "JOB_INTERRUPTED": "The analysis was interrupted. Please try again.",
}


def safe_message(code: str | None) -> str:
    return SAFE_MESSAGES.get(code or "", "The analysis failed.")


class JobRunner:
    """Background analysis runner: load files -> call provider -> validate contract -> persist."""

    def __init__(
        self,
        db: Database,
        storage: StorageBackend,
        provider: AnalysisProvider,
        settings: Settings,
    ) -> None:
        self.db = db
        self.storage = storage
        self.provider = provider
        self.settings = settings
        self.tasks: set[asyncio.Task[None]] = set()

    def submit(self, job_id: uuid.UUID) -> None:
        task = asyncio.create_task(self._run(job_id))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def shutdown(self, timeout: float = 10.0) -> None:
        if self.tasks:
            _, pending = await asyncio.wait(self.tasks, timeout=timeout)
            for task in pending:
                task.cancel()

    async def _run(self, job_id: uuid.UUID) -> None:
        try:
            await self._execute(job_id)
        except Exception:
            logger.exception("job_crashed", extra={"ctx": {"job_id": str(job_id)}})
            await self._fail(job_id, "INTERNAL_ERROR")

    async def _fail(
        self, job_id: uuid.UUID, code: str, started: float | None = None
    ) -> None:
        async with self.db.session_factory() as session:
            job = await repo.get_job_any(session, job_id)
            if job is None or job.status in ("completed", "cancelled"):
                return
            job.status = "failed"
            job.error_code = code
            job.finished_at = utcnow()
            if started is not None:
                job.total_ms = round((time.perf_counter() - started) * 1000, 1)
            await session.commit()
        logger.warning(
            "job_failed", extra={"ctx": {"job_id": str(job_id), "code": code}}
        )

    async def _execute(self, job_id: uuid.UUID) -> None:
        async with self.db.session_factory() as session:
            job = await repo.get_job_any(session, job_id)
            if job is None or job.status != "queued":
                return
            job.status = "processing"
            job.started_at = utcnow()
            await session.commit()
            domain = job.domain
            rb = await repo.get_document_any(session, job.rulebook_document_id)
            case = await repo.get_document_any(session, job.case_document_id)
        if rb is None or case is None:
            await self._fail(job_id, "FILE_MISSING")
            return

        started = time.perf_counter()
        try:
            rb_bytes = await self.storage.load(rb.storage_key)
            case_bytes = await self.storage.load(case.storage_key)
        except Exception:  # noqa: BLE001
            await self._fail(job_id, "FILE_MISSING", started)
            return

        inp = AnalysisInput(
            job_id=str(job_id),
            domain=domain,
            rulebook_pdf=rb_bytes,
            case_pdf=case_bytes,
            rulebook_filename=rb.original_filename,
            case_filename=case.original_filename,
            rulebook_pages=rb.page_count,
            case_pages=case.page_count,
        )
        max_page = max(rb.page_count, case.page_count)
        provider_name = self.provider.name
        try:
            result = await self._call(self.provider, inp, domain, max_page)
        except (
            TimeoutError,
            ProviderUnavailable,
            ProviderError,
            ContractViolation,
        ) as exc:
            code = self._code_for(exc)
            if isinstance(exc, ContractViolation):
                logger.warning(
                    "contract_violation",
                    extra={"ctx": {"job_id": str(job_id), "fields": exc.fields}},
                )
            logger.warning(
                "provider_failed",
                exc_info=True,
                extra={
                    "ctx": {
                        "job_id": str(job_id),
                        "provider": self.provider.name,
                        "code": code,
                        "reason": str(exc)[:500],
                    }
                },
            )
            if self.settings.DEMO_FALLBACK_TO_MOCK:
                provider_name = "mock-fallback"
                result = await self._call(MockProvider(), inp, domain, max_page)
            else:
                await self._fail(job_id, code, started)
                return

        elapsed = round((time.perf_counter() - started) * 1000, 1)
        async with self.db.session_factory() as session:
            job = await repo.get_job_any(session, job_id)
            if job is None:
                return
            job.status = "completed"
            job.provider = provider_name
            job.result = result.model_dump()
            job.finished_at = utcnow()
            job.ttfb_ms = elapsed
            job.total_ms = elapsed
            await repo.add_draft(session, job_id, result.draft_letter, created_by="ai")
            await session.commit()
        logger.info(
            "job_completed",
            extra={
                "ctx": {
                    "job_id": str(job_id),
                    "provider": provider_name,
                    "total_ms": elapsed,
                }
            },
        )

    async def _call(
        self,
        provider: AnalysisProvider,
        inp: AnalysisInput,
        domain: str,
        max_page: int,
    ) -> AnalysisResult:
        raw = await asyncio.wait_for(
            provider.analyze(inp), self.settings.ANALYSIS_TIMEOUT_SECONDS
        )
        return validate_result(raw, expected_domain=domain, max_page=max_page)

    @staticmethod
    def _code_for(exc: Exception) -> str:
        if isinstance(exc, TimeoutError):
            return "AI_TIMEOUT"
        if isinstance(exc, ProviderUnavailable):
            return "PROVIDER_UNAVAILABLE"
        if isinstance(exc, ContractViolation):
            return "INVALID_AI_RESPONSE"
        return "PROVIDER_ERROR"


# ---------------- Route Helpers & Endpoints ----------------


def job_to_response(job: AnalysisJob, escalated: bool = False) -> JobResponse:
    error = (
        JobError(code=job.error_code, message=safe_message(job.error_code))
        if job.error_code
        else None
    )
    return JobResponse(
        job_id=job.id,
        status=cast(Any, job.status),
        domain=cast(Any, job.domain),
        provider=job.provider,
        result=AnalysisResult.model_validate(job.result) if job.result else None,
        error=error,
        timings=Timings(ttfb_ms=job.ttfb_ms, total_ms=job.total_ms),
        escalated=escalated,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _summary(job: AnalysisJob) -> JobSummary:
    return JobSummary(
        job_id=job.id,
        status=cast(Any, job.status),
        domain=cast(Any, job.domain),
        created_at=job.created_at,
        finished_at=job.finished_at,
    )


async def _own_job(db: AsyncSession, user: AuthUser, job_id: uuid.UUID) -> AnalysisJob:
    job = await repo.get_job(db, user.user_id, job_id)
    if job is None:
        raise AppError("ANALYSIS_NOT_FOUND", "Analysis not found.", 404)
    return job


@router.post(
    "/analyze",
    response_model=JobResponse,
    status_code=202,
    summary="Start an analysis (returns a job; poll or stream for the result)",
    dependencies=[Depends(rate_limit("analyze"))],
)
async def analyze(
    body: AnalyzeRequest,
    request: Request,
    response: Response,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(max_length=128)] = None,
) -> JobResponse:
    if idempotency_key:
        prior = await repo.find_job_by_idempotency(db, user.user_id, idempotency_key)
        if prior is not None:
            response.status_code = 200
            return job_to_response(prior)

    rulebook = await repo.get_document(db, user.user_id, body.rulebook_document_id)
    case = await repo.get_document(db, user.user_id, body.case_document_id)
    if rulebook is None or case is None:
        raise AppError(
            "DOCUMENT_NOT_FOUND", "One or both documents were not found.", 404
        )
    if rulebook.role != "rulebook" or case.role != "case":
        raise AppError(
            "DOCUMENT_ROLE_MISMATCH", "Document roles do not match the request.", 422
        )
    if rulebook.domain != body.domain or case.domain != body.domain:
        raise AppError(
            "DOMAIN_MISMATCH", "Documents were uploaded for a different domain.", 422
        )

    dedup_key = repo.make_dedup_key(
        user.user_id, case.sha256, rulebook.sha256, body.domain
    )
    if not body.force:
        existing = await repo.find_reusable_job(db, dedup_key)
        if existing is not None:
            response.status_code = 200
            return job_to_response(existing)
    else:
        active = await repo.find_reusable_job(db, dedup_key, include_completed=False)
        if active is not None:
            response.status_code = 200
            return job_to_response(active)

    runner = request.app.state.runner
    try:
        job = await repo.create_job(
            db,
            user_id=user.user_id,
            session_id=case.session_id,
            case_document_id=case.id,
            rulebook_document_id=rulebook.id,
            domain=body.domain,
            provider=runner.provider.name,
            idempotency_key=idempotency_key,
            dedup_key=dedup_key,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = await repo.find_reusable_job(db, dedup_key, include_completed=False)
        if existing is None and idempotency_key:
            existing = await repo.find_job_by_idempotency(
                db, user.user_id, idempotency_key
            )
        if existing is None:
            raise
        response.status_code = 200
        return job_to_response(existing)

    runner.submit(job.id)
    return job_to_response(job)


@router.get(
    "/analysis/{analysis_id}",
    response_model=JobResponse,
    summary="Get analysis status/result",
)
async def get_analysis(
    analysis_id: uuid.UUID,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JobResponse:
    job = await _own_job(db, user, analysis_id)
    approval = await repo.get_approval(db, job.id)
    return job_to_response(job, escalated=approval is not None)


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get(
    "/analysis/{analysis_id}/stream",
    summary="Server-Sent Events: honest status updates and final validated result",
)
async def stream_analysis(
    analysis_id: uuid.UUID,
    request: Request,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StreamingResponse:
    await _own_job(db, user, analysis_id)
    settings = request.app.state.settings
    factory = request.app.state.db.session_factory

    async def events() -> AsyncIterator[str]:
        last: str | None = None
        deadline = time.monotonic() + settings.ANALYSIS_TIMEOUT_SECONDS + 15
        while time.monotonic() < deadline:
            if await request.is_disconnected():
                return
            async with factory() as session:
                job = await repo.get_job(session, user.user_id, analysis_id)
            if job is None:
                yield _sse(
                    "error",
                    {"code": "ANALYSIS_NOT_FOUND", "message": "Analysis not found."},
                )
                return
            if job.status != last:
                last = job.status
                yield _sse("status", {"status": job.status})
            if job.status == "completed":
                yield _sse("final", job.result or {})
                return
            if job.status in ("failed", "cancelled"):
                yield _sse(
                    "error",
                    {
                        "code": job.error_code or "FAILED",
                        "message": safe_message(job.error_code),
                    },
                )
                return
            yield ": keep-alive\n\n"
            await asyncio.sleep(settings.STREAM_POLL_SECONDS)
        yield _sse(
            "error",
            {
                "code": "STREAM_TIMEOUT",
                "message": "Timed out waiting for the analysis.",
            },
        )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/history", response_model=HistoryResponse, summary="Paginated analysis history"
)
async def history(
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HistoryResponse:
    jobs, total = await repo.list_jobs(db, user.user_id, limit, offset)
    return HistoryResponse(
        items=[_summary(j) for j in jobs], total=total, limit=limit, offset=offset
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionResponse,
    summary="Session with its documents and jobs",
)
async def get_session(
    session_id: uuid.UUID,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionResponse:
    session = await repo.get_session(db, user.user_id, session_id)
    if session is None:
        raise AppError("SESSION_NOT_FOUND", "Session not found.", 404)
    docs = await repo.list_documents_for_session(db, session.id)
    jobs = await repo.list_jobs_for_session(db, session.id)
    return SessionResponse(
        session_id=session.id,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
        documents=[document_meta(d) for d in docs],
        jobs=[_summary(j) for j in jobs],
    )


@router.post(
    "/analysis/{analysis_id}/drafts",
    response_model=DraftResponse,
    status_code=201,
    summary="Save a new draft version",
)
async def save_draft(
    analysis_id: uuid.UUID,
    body: DraftCreate,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DraftResponse:
    job = await _own_job(db, user, analysis_id)
    draft = await repo.add_draft(
        db, job.id, body.content, created_by=user.user_id, tone=body.tone
    )
    await db.commit()
    return DraftResponse.model_validate(draft)


@router.get(
    "/analysis/{analysis_id}/drafts",
    response_model=list[DraftResponse],
    summary="Draft version history",
)
async def list_drafts(
    analysis_id: uuid.UUID,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DraftResponse]:
    job = await _own_job(db, user, analysis_id)
    return [DraftResponse.model_validate(d) for d in await repo.list_drafts(db, job.id)]


ALLOWED_TONES = ("Polite", "Professional", "Firm", "Aggressive")


@router.post(
    "/analysis/{analysis_id}/rewrite-tone",
    response_model=RewriteToneResponse,
    summary="Rewrite the current draft in a different tone",
)
async def rewrite_tone(
    analysis_id: uuid.UUID,
    body: RewriteToneRequest,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RewriteToneResponse:
    await _own_job(db, user, analysis_id)

    tone = body.tone.strip().title()
    if tone not in ALLOWED_TONES:
        raise AppError(
            "INVALID_TONE",
            "Tone must be Polite, Professional, Firm or Aggressive.",
            422,
        )

    current_text = body.current_text.strip()
    if not current_text:
        raise AppError("EMPTY_DRAFT", "There is no draft text to rewrite.", 422)

    from app.ai_pipeline.llm import generate_response

    system_prompt = (
        "You are an expert editor for professional case correspondence. "
        "Rewrite the supplied text in the requested tone while preserving every "
        "fact, number, citation and instruction exactly. Do not add or remove "
        "claims. Return only the rewritten text, with no preamble, quotation "
        "marks, Markdown or commentary."
    )
    user_prompt = (
        f"Rewrite the following text in a {tone} tone. "
        "Keep the meaning identical but change the phrasing.\n\n"
        f"TEXT:\n{current_text}"
    )

    try:
        rewritten = await asyncio.to_thread(
            generate_response, system_prompt, user_prompt
        )
    except Exception as exc:  # missing key or upstream provider failure
        logger.warning(
            "tone_rewrite_failed",
            extra={
                "ctx": {
                    "job_id": str(analysis_id),
                    "tone": tone,
                    "reason": str(exc)[:300],
                }
            },
        )
        raise AppError(
            "REWRITE_FAILED",
            "Could not rewrite this draft right now. Please try again.",
            502,
        ) from exc

    text = rewritten.strip()
    if not text:
        raise AppError(
            "REWRITE_EMPTY",
            "The AI returned an empty rewrite. Please try again.",
            502,
        )
    return RewriteToneResponse(tone=tone, text=text)


@router.post(
    "/analysis/{analysis_id}/escalate",
    response_model=ApprovalResponse,
    status_code=201,
    summary="Escalate to a manager",
)
async def escalate(
    analysis_id: uuid.UUID,
    body: EscalateRequest,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApprovalResponse:
    job = await _own_job(db, user, analysis_id)
    if await repo.get_approval(db, job.id) is not None:
        raise AppError("ALREADY_ESCALATED", "This analysis was already escalated.", 409)
    approval = await repo.create_approval(db, job.id, body.reason, user.user_id)
    await db.commit()
    return ApprovalResponse.model_validate(approval)


@router.get(
    "/approvals",
    response_model=list[ApprovalResponse],
    summary="Pending approvals (managers only)",
)
async def pending_approvals(
    _: Annotated[AuthUser, Depends(require_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ApprovalResponse]:
    return [
        ApprovalResponse.model_validate(a)
        for a in await repo.list_pending_approvals(db)
    ]


@router.post(
    "/analysis/{analysis_id}/approve",
    response_model=ApprovalResponse,
    summary="Approve or reject (managers only)",
)
async def decide(
    analysis_id: uuid.UUID,
    body: ApprovalDecision,
    manager: Annotated[AuthUser, Depends(require_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApprovalResponse:
    approval = await repo.get_approval(db, analysis_id)
    if approval is None:
        raise AppError(
            "APPROVAL_NOT_FOUND", "No escalation exists for this analysis.", 404
        )
    if approval.status != "pending":
        raise AppError("ALREADY_DECIDED", "This escalation was already decided.", 409)
    approval.status = "approved" if body.approved else "rejected"
    approval.approved_by = manager.user_id
    approval.note = body.note
    approval.decided_at = utcnow()
    await db.commit()
    return ApprovalResponse.model_validate(approval)
