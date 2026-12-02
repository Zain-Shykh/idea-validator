"""Read M3's run event stream without consuming entries."""

import logging
from collections.abc import AsyncIterator
from time import time
from typing import cast

from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from common.contracts.core import RunEvent, RunEventType

log = logging.getLogger(__name__)


async def run_events(
    redis: Redis, run_id: str, cursor: str, *, terminal: bool, expires_at: int
) -> AsyncIterator[str]:
    yield ": connected\n\n"
    while time() < expires_at:
        try:
            rows = await redis.xread({f"run:{run_id}:events": cursor}, count=64, block=5000)
        except RedisError:
            log.warning("Run event stream unavailable")
            return
        if not rows:
            if terminal:
                return
            yield ": keep-alive\n\n"
            continue
        for _, events in cast(list[tuple[bytes, list[tuple[bytes, dict[bytes, bytes]]]]], rows):
            for entry_id, fields in events:
                cursor = entry_id.decode("ascii")
                try:
                    event = RunEvent.model_validate_json(fields.get(b"event", b""))
                except ValidationError:
                    log.warning("Skipping invalid run event")
                    continue
                if event.run_id != run_id:
                    log.warning("Skipping mismatched run event")
                    continue
                yield (
                    f"id: {cursor}\nevent: {event.type.value}\ndata: {event.model_dump_json()}\n\n"
                )
                if event.type is RunEventType.RUN_FINISHED:
                    return
