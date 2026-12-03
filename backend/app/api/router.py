"""Central API router: root, health/readiness probes and versioned /api/v1 routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.endpoints import analyze, upload
from app.db.database import AuthUser, get_current_user, get_db, rate_limit
from app.services.crustdata import EnrichRequest, EnrichResponse

api_router = APIRouter()


@api_router.get("/", tags=["health"], summary="Root service metadata")
async def root(request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    return {
        "service": settings.APP_NAME,
        "status": "ok",
        "version": "1.0.0",
        "docs": "/docs",
    }


@api_router.get("/health", tags=["health"], summary="Liveness probe")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get(
    "/ready", tags=["health"], summary="Readiness probe (database + storage)"
)
async def ready(request: Request) -> JSONResponse:
    checks: dict[str, object] = {}
    ok = True
    try:
        checks["database_ms"] = await request.app.state.db.ping()
    except Exception:  # noqa: BLE001
        checks["database"] = "unavailable"
        ok = False
    try:
        storage_ok = await request.app.state.storage.healthy()
    except Exception:  # noqa: BLE001
        storage_ok = False
    checks["storage"] = "ok" if storage_ok else "unavailable"
    ok = ok and storage_ok
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ready" if ok else "degraded", "checks": checks},
    )


v1 = APIRouter(prefix="/api/v1")
v1.include_router(upload.router)
v1.include_router(analyze.router)


@v1.post(
    "/business/enrich",
    response_model=EnrichResponse,
    tags=["business"],
    summary="Auto-fill business context for a detected company name",
    dependencies=[Depends(rate_limit("enrich"))],
)
async def enrich_business(
    body: EnrichRequest,
    request: Request,
    _: Annotated[AuthUser, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrichResponse:
    result: EnrichResponse = await request.app.state.crustdata.lookup(
        db, body.company_name
    )
    return result


api_router.include_router(v1)
