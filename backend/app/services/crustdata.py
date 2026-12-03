"""Crustdata Smart Auto-Fill enrichment with strict credit conservation."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import database as repo
from app.db.database import AppError, CircuitBreaker, Settings
from app.db.models import utcnow

logger = logging.getLogger("expertos.crustdata")

DEFAULT_BASE_URL = "https://api.crustdata.com"
ENRICH_PATH = "/company/enrich"
API_VERSION = "2025-11-01"
ENRICH_FIELDS = ["basic_info", "taxonomy", "revenue"]
MAX_RESPONSE_BYTES = 1_000_000
_SUFFIXES = {
    "inc",
    "llc",
    "ltd",
    "corp",
    "corporation",
    "co",
    "company",
    "pvt",
    "limited",
    "plc",
}
_PII = re.compile(r"(@|\b\d{3}-\d{2}-\d{4}\b|\b\d{10,}\b)")

# Local development mock fixtures (fictional values, never live Crustdata output).
_MOCK_FIXTURES: dict[str, dict[str, Any]] = {
    "acme": {
        "company_name": "Acme Corporation",
        "industry": "Manufacturing",
        "revenue": "$50M-$100M",
        "confidence": 0.9,
    },
    "globex": {
        "company_name": "Globex Corporation",
        "industry": "Technology",
        "revenue": "$100M-$500M",
        "confidence": 0.9,
    },
    "initech": {
        "company_name": "Initech",
        "industry": "Software",
        "revenue": "$10M-$50M",
        "confidence": 0.8,
    },
    "bluecross sample health": {
        "company_name": "BlueCross Sample Health",
        "industry": "Health Insurance",
        "revenue": "$1B+",
        "confidence": 0.85,
    },
}


class EnrichRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str = Field(min_length=2, max_length=100)


class CompanyInfo(BaseModel):
    company_name: str
    industry: str | None = None
    revenue: str | None = None
    source: Literal["mock", "live"]
    fetched_at: datetime
    confidence: float | None = None


class EnrichResponse(BaseModel):
    status: Literal["found", "not_found", "disabled"]
    source: Literal["cache", "mock", "live"] | None = None
    company: CompanyInfo | None = None


class CrustdataError(AppError):
    pass


class CrustdataBlocked(CrustdataError):
    def __init__(self, message: str) -> None:
        super().__init__("ENRICHMENT_UNAVAILABLE", message, 503)


class CrustdataTimeout(CrustdataError):
    def __init__(self) -> None:
        super().__init__("UPSTREAM_TIMEOUT", "Company enrichment timed out.", 504)


class CrustdataRateLimited(CrustdataError):
    def __init__(self, retry_after: str | None = None) -> None:
        headers = {"Retry-After": retry_after} if retry_after else {}
        super().__init__(
            "UPSTREAM_RATE_LIMITED",
            "Company enrichment is rate limited.",
            429,
            headers,
        )


def normalize_company_key(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", name.lower())
    tokens = [t for t in cleaned.split() if t not in _SUFFIXES]
    return " ".join(tokens)[:128]


def sanitize_company_name(name: str) -> str:
    """Allow only a plain company name upstream; reject PII-like strings."""
    cleaned = " ".join(name.split())
    if not (2 <= len(cleaned) <= 100) or _PII.search(cleaned):
        raise AppError(
            "INVALID_COMPANY_NAME", "Company name is not valid for enrichment.", 422
        )
    return cleaned


def _fmt_usd(amount: float) -> str:
    for threshold, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if amount >= threshold:
            return f"${amount / threshold:g}{suffix}"
    return f"${amount:g}"


def _number(value: Any) -> float | None:
    return (
        float(value)
        if isinstance(value, int | float) and not isinstance(value, bool)
        else None
    )


def _revenue_range(revenue: Any) -> str | None:
    estimated = revenue.get("estimated") if isinstance(revenue, dict) else None
    if not isinstance(estimated, dict):
        return None
    lo = _number(estimated.get("lower_bound_usd"))
    hi = _number(estimated.get("upper_bound_usd"))
    if lo is not None and hi is not None:
        return f"{_fmt_usd(lo)}-{_fmt_usd(hi)}"
    if lo is not None:
        return f"{_fmt_usd(lo)}+"
    if hi is not None:
        return f"up to {_fmt_usd(hi)}"
    return None


def _first_text(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, list):
        return next(
            (v.strip() for v in value if isinstance(v, str) and v.strip()), None
        )
    return None


class CrustdataService:
    """Business enrichment service with kill switch, DB caching and hard live-call cap."""

    def __init__(
        self, settings: Settings, http: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http = http
        self._locks: dict[str, asyncio.Lock] = {}
        self._ledger_lock = asyncio.Lock()
        self._breaker = CircuitBreaker("Crustdata")
        self._owns_http = http is None

    async def aclose(self) -> None:
        if self._http is not None and self._owns_http:
            await self._http.aclose()
            self._http = None

    async def lookup(self, db: AsyncSession, company_name: str) -> EnrichResponse:
        if not self.settings.CRUSTDATA_ENABLED:
            return EnrichResponse(status="disabled", source=None, company=None)

        name = sanitize_company_name(company_name)
        key = normalize_company_key(name)
        if not key:
            raise AppError(
                "INVALID_COMPANY_NAME",
                "Company name is not valid for enrichment.",
                422,
            )
        source: Literal["mock", "live"] = (
            "live" if self.settings.CRUSTDATA_MODE == "live" else "mock"
        )

        cached = await self._from_cache(db, key, source)
        if cached is not None:
            return cached

        lock = self._locks.setdefault(f"{source}:{key}", asyncio.Lock())
        async with lock:
            cached = await self._from_cache(db, key, source)
            if cached is not None:
                return cached
            payload = await (
                self._mock_fetch(key)
                if source == "mock"
                else self._live_fetch(db, name)
            )
            return await self._store(db, key, source, payload)

    async def _from_cache(
        self, db: AsyncSession, key: str, source: str
    ) -> EnrichResponse | None:
        row = await repo.get_cached_context(db, key, source)
        if row is None:
            return None
        if not row.found or not row.payload:
            return EnrichResponse(status="not_found", source="cache", company=None)
        return EnrichResponse(
            status="found", source="cache", company=CompanyInfo(**row.payload)
        )

    async def _store(
        self,
        db: AsyncSession,
        key: str,
        source: Literal["mock", "live"],
        payload: dict[str, Any] | None,
    ) -> EnrichResponse:
        if payload is None:
            await repo.put_cached_context(
                db, key, source, False, None, self.settings.CRUSTDATA_NEGATIVE_CACHE_TTL
            )
            await db.commit()
            return EnrichResponse(status="not_found", source=source, company=None)
        company = CompanyInfo(
            company_name=payload["company_name"],
            industry=payload.get("industry"),
            revenue=payload.get("revenue"),
            source=source,
            fetched_at=utcnow(),
            confidence=payload.get("confidence"),
        )
        await repo.put_cached_context(
            db,
            key,
            source,
            True,
            company.model_dump(mode="json"),
            self.settings.CRUSTDATA_CACHE_TTL,
        )
        await db.commit()
        return EnrichResponse(status="found", source=source, company=company)

    async def _mock_fetch(self, key: str) -> dict[str, Any] | None:
        entry = _MOCK_FIXTURES.get(key)
        return dict(entry) if isinstance(entry, dict) else None

    async def _live_fetch(self, db: AsyncSession, name: str) -> dict[str, Any] | None:
        if not self.settings.CRUSTDATA_API_KEY:
            raise CrustdataBlocked("CRUSTDATA_API_KEY is not configured.")
        self._breaker.before_call()
        request = self._build_live_request(name)

        async with self._ledger_lock:
            used = await repo.get_ledger_count(db, "crustdata")
            if used >= self.settings.CRUSTDATA_MAX_LIVE_CALLS:
                raise CrustdataBlocked(
                    f"Live Crustdata call cap reached ({used}/{self.settings.CRUSTDATA_MAX_LIVE_CALLS})."
                )
            await repo.increment_ledger(db, "crustdata")
            await db.commit()

        logger.info(
            "crustdata_live_call",
            extra={
                "ctx": {
                    "method": request["method"],
                    "path": request["url"].split("?")[0],
                }
            },
        )
        response = await self._send(request)
        return self._normalize_live(response)

    def _build_live_request(self, name: str) -> dict[str, Any]:
        base = (self.settings.CRUSTDATA_BASE_URL or DEFAULT_BASE_URL).rstrip("/")
        return {
            "method": "POST",
            "url": f"{base}{ENRICH_PATH}",
            "headers": {
                "authorization": f"Bearer {self.settings.CRUSTDATA_API_KEY}",
                "content-type": "application/json",
                "x-api-version": API_VERSION,
            },
            "json": {"names": [name], "fields": ENRICH_FIELDS},
        }

    def _normalize_live(self, response: Any) -> dict[str, Any] | None:
        if not isinstance(response, list):
            raise CrustdataError(
                "UPSTREAM_BAD_RESPONSE",
                "Company enrichment returned an unexpected response.",
                502,
            )
        candidates: list[dict[str, Any]] = []
        for entry in response:
            matches = entry.get("matches") if isinstance(entry, dict) else None
            candidates.extend(
                m
                for m in (matches or [])
                if isinstance(m, dict) and isinstance(m.get("company_data"), dict)
            )
        if not candidates:
            return None

        def score(match: dict[str, Any]) -> float:
            value = _number(match.get("confidence_score"))
            return -1.0 if value is None else value

        best = max(candidates, key=score)
        data = best["company_data"]
        basic = (
            data.get("basic_info") if isinstance(data.get("basic_info"), dict) else {}
        )
        taxonomy = (
            data.get("taxonomy") if isinstance(data.get("taxonomy"), dict) else {}
        )
        company_name = _first_text(basic.get("name"))
        if company_name is None:
            return None
        naics = taxonomy.get("primary_naics_detail")
        industry = (
            _first_text(taxonomy.get("professional_network_industry"))
            or _first_text(taxonomy.get("professional_network_industries"))
            or _first_text(taxonomy.get("categories"))
            or _first_text(naics.get("industry") if isinstance(naics, dict) else None)
        )
        return {
            "company_name": company_name,
            "industry": industry,
            "revenue": _revenue_range(data.get("revenue")),
            "confidence": score(best) if score(best) >= 0 else None,
        }

    def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    self.settings.CRUSTDATA_TIMEOUT_SECONDS, connect=5.0
                ),
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._http

    async def _send(self, request: dict[str, Any]) -> Any:
        total = self.settings.CRUSTDATA_TIMEOUT_SECONDS
        try:
            async with asyncio.timeout(total):
                async with self._client().stream(
                    request["method"],
                    request["url"],
                    headers=request.get("headers"),
                    json=request.get("json"),
                ) as resp:
                    status = resp.status_code
                    retry_after = resp.headers.get("retry-after")
                    body = bytearray()
                    async for chunk in resp.aiter_bytes():
                        body += chunk
                        if len(body) > MAX_RESPONSE_BYTES:
                            raise CrustdataError(
                                "UPSTREAM_RESPONSE_TOO_LARGE",
                                "Company enrichment response too large.",
                                502,
                            )
        except (TimeoutError, httpx.TimeoutException) as exc:
            self._breaker.record_failure()
            raise CrustdataTimeout() from exc
        except httpx.HTTPError as exc:
            self._breaker.record_failure()
            raise CrustdataError(
                "UPSTREAM_ERROR", "Company enrichment failed.", 502
            ) from exc

        if status == 429:
            raise CrustdataRateLimited(retry_after)
        if status == 404:
            self._breaker.record_success()
            return []
        if status in (401, 403):
            raise CrustdataError(
                "UPSTREAM_AUTH_FAILED",
                "Company enrichment credentials were rejected.",
                502,
            )
        if status == 402:
            raise CrustdataError(
                "UPSTREAM_CREDITS_EXHAUSTED",
                "Company enrichment credits are exhausted.",
                502,
            )
        if status == 400:
            raise CrustdataError(
                "UPSTREAM_BAD_REQUEST",
                "Company enrichment rejected the request.",
                502,
            )
        if status >= 400:
            self._breaker.record_failure()
            raise CrustdataError("UPSTREAM_ERROR", "Company enrichment failed.", 502)
        self._breaker.record_success()
        try:
            return json.loads(bytes(body))
        except ValueError as exc:
            raise CrustdataError(
                "UPSTREAM_BAD_RESPONSE",
                "Company enrichment returned an unexpected response.",
                502,
            ) from exc
