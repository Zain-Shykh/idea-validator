"""M6 transactional evidence API with an explicit A1 smoke fixture."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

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
from kb.models import Model, OnnxModel
from kb.settings import Settings
from kb.store import Store

INDEX_VERSION = "a1-empty"


def build_app(settings: Settings | None = None, *, model: Model | None = None) -> FastAPI:
    settings = settings or Settings()
    store: Store | None = None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        nonlocal store
        url = settings.db_url()
        if not settings.fixture and url:
            encoder = model or await run_in_threadpool(
                OnnxModel, settings.model_dir, offline=settings.offline_models
            )
            assert encoder is not None
            store = Store(url, encoder)
        try:
            yield
        finally:
            if store:
                await run_in_threadpool(store.engine.dispose)
                store = None

    def index() -> Store:
        if store is None:
            raise ApiError(503, "KB_UNAVAILABLE", "Knowledge index is unavailable")
        return store

    def ready() -> bool:
        try:
            return settings.fixture or (store is not None and store.ready())
        except SQLAlchemyError:
            return False

    api = create_app("kb", ready, settings=settings, lifespan=lifespan)

    @api.post("/search")
    def search(request: SearchRequest) -> SearchResponse:
        if settings.fixture:
            return SearchResponse(results=[], index_version=INDEX_VERSION)
        if len(request.query) > 8_000:
            raise ApiError(422, "QUERY_TOO_LONG", "Query exceeds 8000 characters")
        try:
            return index().search(request)
        except (ValueError, RuntimeError, SQLAlchemyError):
            raise ApiError(503, "SEARCH_UNAVAILABLE", "Knowledge search is unavailable") from None

    @api.post("/evidence")
    def evidence(request: EvidenceRequest) -> EvidenceResponse:
        if len(request.ids) > 1000:
            raise ApiError(422, "TOO_MANY_IDS", "Request at most 1000 evidence IDs")
        if settings.fixture:
            return EvidenceResponse(items=[], missing=request.ids)
        return index().get_evidence(request.ids)

    @api.get("/cards/{card_id}")
    def card(card_id: str) -> IdeaCard:
        if settings.fixture:
            raise ApiError(404, "NOT_FOUND", "The A1 index is empty")
        return index().get_card(card_id)

    @api.get("/stats")
    def stats() -> KbStats:
        if settings.fixture:
            return KbStats(cards_by_source={}, cards_by_niche={}, kb_version=INDEX_VERSION)
        return index().stats()

    @api.post("/ingest")
    def ingest(
        items: list[RawItem],
        key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> IngestResponse:
        if settings.fixture:
            raise ApiError(501, "A1_STUB", "Ingestion is disabled in the A1 fixture")
        if len(items) > 1500:
            raise ApiError(422, "BATCH_TOO_LARGE", "Send at most 1500 raw items")
        if key is not None and not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,160}", key):
            raise ApiError(422, "INVALID_IDEMPOTENCY_KEY", "Invalid idempotency key")
        try:
            return index().ingest(items, key)
        except (ValueError, RuntimeError, SQLAlchemyError):
            raise ApiError(503, "INDEX_UNAVAILABLE", "Ingestion did not commit") from None

    return api


app = build_app()
