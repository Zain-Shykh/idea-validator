"""M4 on-demand collection through the internal Tool Layer."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Response

from common.context import safe_id
from common.contracts.core import TraceKind
from common.contracts.scouts import ScoutRequest, ScoutResponse
from common.service import ApiError, create_app
from common.trace import TraceClient
from scouts.collect import Collector, Settings


def build_app(settings: Settings | None = None, *, collector: Collector | None = None) -> FastAPI:
    settings = settings or Settings()
    collector = collector or Collector(settings)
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
            await collector.aclose()
            with suppress(TimeoutError):
                async with asyncio.timeout(3):
                    await trace.aclose()

    app = create_app(
        "scouts", lambda: collector.tools is not None, settings=settings, lifespan=lifespan
    )

    @app.post("/scout")
    async def scout(body: ScoutRequest, response: Response) -> ScoutResponse:
        if safe_id(body.run_id) is None:
            raise ApiError(422, "INVALID_RUN_ID", "Use a valid run identifier")
        with trace.step("scouts", TraceKind.TOOL_CALL, tool="scout", run_id=body.run_id) as step:
            report = await collector.collect(body)
            step.output = json.dumps(report.summary())
        response.headers["X-Scout-Collected"] = str(len(report.records))
        response.headers["X-Scout-Outcome"] = report.outcome
        response.headers["X-Scout-Receiver"] = report.receiver
        if report.receiver_status is not None:
            response.headers["X-Scout-Receiver-Status"] = str(report.receiver_status)
        return report.response()

    return app


app = build_app()
