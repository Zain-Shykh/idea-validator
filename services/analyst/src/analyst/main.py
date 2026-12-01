"""The typed Analyst API backed by the current atomic snapshot."""

import math
import re
from datetime import UTC, datetime

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from analyst.store import Settings, Store
from common.contracts.analyst import (
    GapsResponse,
    Niche,
    NicheListResponse,
    NicheMatchRequest,
    NicheSeriesResponse,
)
from common.service import ApiError, create_app


def matching(snapshot: dict, request: NicheMatchRequest) -> list[Niche]:
    def tokens(value: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", value.lower()))

    interests = tokens(" ".join(request.profile.interests + request.profile.skills))
    wish = tokens(request.niche_wish or "")
    results = []
    for item in snapshot["niches"].values():
        niche = Niche.model_validate(item["niche"])
        terms = set(item["terms"])
        if wish and not terms & wish:
            continue
        profile_overlap = len(terms & interests)
        if not profile_overlap and not wish:
            continue
        weight = {"rising": 1.2, "flat": 1, "saturated": 0.8}[niche.trend_label]
        query = interests | wish
        cosine = len(terms & query) / math.sqrt(len(query) * len(terms))
        results.append(niche.model_copy(update={"match_score": round(min(1, cosine * weight), 8)}))
    return sorted(results, key=lambda row: (-(row.match_score or 0), row.niche_id))


def build_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    url = settings.url()
    store = Store(url) if url and not settings.fixture else None

    def snapshot() -> dict:
        if settings.fixture:
            return {"niches": {}}
        if not store:
            raise ApiError(503, "ANALYST_NOT_READY", "Configure the Analyst database")
        try:
            return store.read()
        except SQLAlchemyError:
            raise ApiError(503, "ANALYST_NOT_READY", "Analyst snapshot is unavailable") from None

    def ready() -> bool:
        try:
            snapshot()
            return True
        except ApiError:
            return False

    api = create_app("analyst", ready, settings=settings)

    @api.get("/niches")
    def niches() -> NicheListResponse:
        rows = [Niche.model_validate(item["niche"]) for item in snapshot()["niches"].values()]
        return NicheListResponse(niches=sorted(rows, key=lambda row: (-row.size, row.niche_id)))

    @api.post("/niches/match")
    def match(request: NicheMatchRequest) -> NicheListResponse:
        return NicheListResponse(niches=matching(snapshot(), request))

    @api.get("/niches/{niche_id}/series")
    def series(niche_id: str) -> NicheSeriesResponse:
        item = snapshot()["niches"].get(niche_id)
        if item:
            return NicheSeriesResponse.model_validate(item["series"])
        if settings.fixture:
            return NicheSeriesResponse(niche_id=niche_id, series=[])
        raise ApiError(404, "NICHE_NOT_FOUND", "Unknown niche")

    @api.get("/gaps")
    def gaps(niche_id: str | None = None) -> GapsResponse:
        rows = snapshot()["niches"]
        items = rows.values() if niche_id is None else [rows[niche_id]] if niche_id in rows else []
        rows = [gap for item in items for gap in item["gaps"]]
        return GapsResponse(gaps=sorted(rows, key=lambda gap: (-gap["score"], gap["gap_id"])))

    @api.post("/recompute")
    def recompute() -> dict:
        if not store:
            raise ApiError(503, "ANALYST_NOT_READY", "Configure the Analyst database")
        try:
            return store.recompute(datetime.now(UTC).date())
        except (SQLAlchemyError, ValueError):
            raise ApiError(503, "RECOMPUTE_FAILED", "Analyst recompute did not publish") from None

    return api


app = build_app()
