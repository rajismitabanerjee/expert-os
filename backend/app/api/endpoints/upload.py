"""PDF validation and upload/delete endpoints: POST /api/v1/upload, DELETE /api/v1/documents/{id}."""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict
from pypdf import PdfReader
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import database as repo
from app.db.database import AppError, AuthUser, get_current_user, get_db, rate_limit
from app.db.models import Document, UserSession

logger = logging.getLogger("expertos.upload")
router = APIRouter(tags=["upload"])

Domain = Literal["medical", "tax", "tech"]
_FORBIDDEN_MARKERS = (b"/JavaScript", b"/Launch")


class DocumentMeta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    role: Literal["rulebook", "case"]
    domain: Domain
    original_filename: str
    size_bytes: int
    page_count: int
    sha256: str
    created_at: datetime


class UploadResponse(BaseModel):
    session_id: uuid.UUID
    domain: Domain
    rulebook: DocumentMeta
    case: DocumentMeta


@dataclass(frozen=True)
class PdfInfo:
    page_count: int
    sha256: str
    size_bytes: int


def _validate_pdf_sync(data: bytes, max_pages: int) -> PdfInfo:
    if not data:
        raise AppError("EMPTY_FILE", "Uploaded file is empty.", 422)
    if data.lstrip()[:5] != b"%PDF-":
        raise AppError("UNSUPPORTED_FILE_TYPE", "Only PDF files are accepted.", 415)
    if any(marker in data for marker in _FORBIDDEN_MARKERS):
        raise AppError(
            "PDF_ACTIVE_CONTENT",
            "PDFs containing active content are not accepted.",
            422,
        )
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise AppError("PDF_ENCRYPTED", "Encrypted PDFs are not accepted.", 422)
        pages = len(reader.pages)
    except AppError:
        raise
    except Exception as exc:
        raise AppError("INVALID_PDF", "The file is not a readable PDF.", 422) from exc
    if pages < 1:
        raise AppError("INVALID_PDF", "The PDF has no pages.", 422)
    if pages > max_pages:
        raise AppError(
            "PDF_TOO_MANY_PAGES", f"PDF exceeds the {max_pages}-page limit.", 422
        )
    return PdfInfo(
        page_count=pages,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
    )


async def validate_pdf(data: bytes, max_pages: int) -> PdfInfo:
    """Validate PDF magic bytes, encryption, active content, readability and page count."""
    return await asyncio.to_thread(_validate_pdf_sync, data, max_pages)


async def read_limited(upload_file: UploadFile, max_bytes: int) -> bytes:
    """Read an UploadFile in 1 MiB chunks and abort as soon as max_bytes is exceeded."""
    chunks: list[bytes] = []
    total = 0
    while chunk := await upload_file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise AppError(
                "FILE_TOO_LARGE",
                f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.",
                413,
            )
        chunks.append(chunk)
    return b"".join(chunks)


def sanitize_filename(name: str | None) -> str:
    """Strip path traversal components and unsafe characters from uploaded filenames."""
    base = (name or "document.pdf").replace("\\", "/").split("/")[-1]
    cleaned = "".join(c for c in base if c.isalnum() or c in "._- ").strip(" .")
    return (cleaned or "document.pdf")[:200]


def document_meta(doc: Document) -> DocumentMeta:
    """Convert a Document ORM row to its API metadata schema."""
    return DocumentMeta(
        document_id=doc.id,
        role=cast(Any, doc.role),
        domain=cast(Any, doc.domain),
        original_filename=doc.original_filename,
        size_bytes=doc.size_bytes,
        page_count=doc.page_count,
        sha256=doc.sha256,
        created_at=doc.created_at,
    )


async def ensure_session_or_404(
    db: AsyncSession, user_id: str, session_id: uuid.UUID | None
) -> UserSession:
    if (
        session_id is not None
        and await repo.get_session(db, user_id, session_id) is None
    ):
        raise AppError("SESSION_NOT_FOUND", "Session not found.", 404)
    return await repo.ensure_session(db, user_id, session_id)


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=201,
    summary="Upload a Rulebook PDF and a Case PDF",
    dependencies=[Depends(rate_limit("upload"))],
    responses={
        413: {"description": "File too large"},
        415: {"description": "Not a PDF"},
    },
)
async def upload(
    request: Request,
    domain: Annotated[Domain, Form()],
    rulebook: Annotated[
        UploadFile, File(description="Rulebook PDF (policy / tax code / manual)")
    ],
    case: Annotated[
        UploadFile, File(description="Case PDF (denial letter / notice / ticket)")
    ],
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    session_id: Annotated[uuid.UUID | None, Form()] = None,
) -> UploadResponse:
    settings = request.app.state.settings
    storage = request.app.state.storage

    # Validate BOTH files fully before storing anything (atomic pair validation).
    validated: list[tuple[str, str | None, bytes, PdfInfo]] = []
    for role, upload_file in (("rulebook", rulebook), ("case", case)):
        data = await read_limited(upload_file, settings.MAX_UPLOAD_BYTES)
        info = await validate_pdf(data, settings.MAX_PDF_PAGES)
        validated.append((role, upload_file.filename, data, info))

    session = await ensure_session_or_404(db, user.user_id, session_id)
    saved_keys: list[str] = []
    metas: dict[str, DocumentMeta] = {}
    try:
        for role, filename, data, info in validated:
            doc_id = uuid.uuid4()
            key = f"{user.safe_id}/{doc_id}.pdf"
            await storage.save(key, data)
            saved_keys.append(key)
            doc = await repo.create_document(
                db,
                id=doc_id,
                user_id=user.user_id,
                session_id=session.id,
                role=role,
                domain=domain,
                storage_key=key,
                sha256=info.sha256,
                size_bytes=info.size_bytes,
                page_count=info.page_count,
                original_filename=sanitize_filename(filename),
            )
            metas[role] = document_meta(doc)
        await db.commit()
    except Exception:
        await db.rollback()
        for key in saved_keys:
            try:
                await storage.delete(key)
            except Exception:  # noqa: BLE001
                logger.warning("orphan_cleanup_failed")
        raise

    return UploadResponse(
        session_id=session.id,
        domain=domain,
        rulebook=metas["rulebook"],
        case=metas["case"],
    )


@router.delete(
    "/documents/{document_id}",
    status_code=204,
    summary="Delete a document and everything derived from it",
)
async def delete_document(
    document_id: uuid.UUID,
    request: Request,
    user: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    doc = await repo.get_document(db, user.user_id, document_id)
    if doc is None:
        raise AppError("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    key = doc.storage_key
    await repo.delete_document_cascade(db, doc)
    await db.commit()
    try:
        await request.app.state.storage.delete(key)
    except Exception:  # noqa: BLE001
        logger.warning(
            "storage_delete_failed", extra={"ctx": {"document_id": str(document_id)}}
        )
    return Response(status_code=204)
