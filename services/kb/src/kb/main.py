"""M6 A1 empty index. No source, evidence or ingestion side effects."""

from common.contracts.core import IdeaCard
from common.contracts.kb import (
    EvidenceRequest,
    EvidenceResponse,
    IngestResponse,
    KbStats,
    RawItem,
    SearchRequest,
    SearchResponse,
)
from common.service import ApiError, create_app

app = create_app("kb")
INDEX_VERSION = "a1-empty"


@app.post("/search")
async def search(_request: SearchRequest) -> SearchResponse:
    return SearchResponse(results=[], index_version=INDEX_VERSION)


@app.post("/evidence")
async def evidence(request: EvidenceRequest) -> EvidenceResponse:
    return EvidenceResponse(items=[], missing=request.ids)


@app.get("/cards/{card_id}")
async def card(card_id: str) -> IdeaCard:
    raise ApiError(404, "NOT_FOUND", "The A1 index is empty")


@app.get("/stats")
async def stats() -> KbStats:
    return KbStats(cards_by_source={}, cards_by_niche={}, kb_version=INDEX_VERSION)


@app.post("/ingest")
async def ingest(_items: list[RawItem]) -> IngestResponse:
    raise ApiError(501, "A1_STUB", "Corpus ingestion starts in A4")
