"""M7 A1 empty analytics fixture."""

from common.contracts.analyst import (
    GapsResponse,
    NicheListResponse,
    NicheMatchRequest,
    NicheSeriesResponse,
)
from common.service import create_app

app = create_app("analyst")


@app.get("/niches")
async def niches() -> NicheListResponse:
    return NicheListResponse(niches=[])


@app.post("/niches/match")
async def match(_request: NicheMatchRequest) -> NicheListResponse:
    return NicheListResponse(niches=[])


@app.get("/niches/{niche_id}/series")
async def series(niche_id: str) -> NicheSeriesResponse:
    return NicheSeriesResponse(niche_id=niche_id, series=[])


@app.get("/gaps")
async def gaps(niche_id: str | None = None) -> GapsResponse:
    return GapsResponse(gaps=[])
