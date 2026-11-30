"""M5 controlled egress service."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, Response
from pydantic import Field, SecretStr
from pydantic_settings import SettingsConfigDict

from common.context import safe_id
from common.contracts.core import TraceKind
from common.contracts.tools import FetchRequest, FetchResponse, LlmChatRequest, LlmChatResponse
from common.http import IDEMPOTENCY_HEADER
from common.registry import load_budgets
from common.service import ApiError, create_app
from common.settings import ServiceSettings
from common.trace import TraceClient
from tools.chat import Chat, Gemini, Provider
from tools.fetch import Fetcher
from tools.policy import Models, PublicHttps, Sources, read_yaml
from tools.state import Ledger


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="TOOLS_")
    config_dir: Path = Path("config")
    gemini_key: SecretStr = Field(default=SecretStr(""), validation_alias="GEMINI_API_KEY")


def check_run(run_id: str) -> None:
    if safe_id(run_id) is None:
        raise ApiError(422, "INVALID_RUN_ID", "Use a valid run identifier")


def build_app(
    settings: Settings | None = None,
    *,
    http: PublicHttps | None = None,
    provider: Provider | None = None,
) -> FastAPI:
    settings = settings or Settings()
    base = settings.config_dir
    ledger = Ledger(load_budgets(base / "budgets.yaml"))
    fetcher = Fetcher(
        Sources.model_validate(read_yaml(base / "sources.yaml")), http or PublicHttps(), ledger
    )
    models = Models.model_validate(read_yaml(base / "llm-models.yaml"))
    chat = Chat(models, provider or Gemini(settings.gemini_key.get_secret_value()), ledger)
    trace = TraceClient(settings.agentops_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(trace.run_periodic_flush())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            with suppress(TimeoutError):
                async with asyncio.timeout(3):
                    await trace.aclose()

    app = create_app("tools", settings=settings, lifespan=lifespan)
    app.state.fetcher = fetcher
    app.state.chat = chat
    app.state.ledger = ledger

    @app.post("/fetch")
    async def fetch(body: FetchRequest, response: Response) -> FetchResponse:
        check_run(body.run_id)
        with trace.step("tools", TraceKind.TOOL_CALL, tool="fetch", run_id=body.run_id) as step:
            result, location = await fetcher.fetch(body)
            step.cache_hit = result.from_cache
            step.output = json.dumps({"flags": result.injection_flags, "status": result.status})
        response.headers["Content-Location"] = location
        return result

    @app.post("/llm/chat")
    async def complete(
        body: LlmChatRequest,
        key: Annotated[str | None, Header(alias=IDEMPOTENCY_HEADER)] = None,
    ) -> LlmChatResponse:
        check_run(body.run_id)
        # Caller traces already count the numeric usage. Keep service accounting in decision
        # metadata and Tools metrics so M13 does not add the same cost twice.
        with trace.step(
            "tools", TraceKind.DECISION, tool="llm_provider", run_id=body.run_id
        ) as step:
            reply = await chat.chat(body, key)
            step.model = reply.model
            step.output = json.dumps(
                {
                    "tokens_in": reply.tokens_in,
                    "tokens_out": reply.tokens_out,
                    "cost_usd": reply.cost_usd,
                    "cache_hit": reply.cache_hit,
                }
            )
        return reply

    return app


app = build_app()
