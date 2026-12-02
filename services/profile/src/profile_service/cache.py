"""Verdict cache. M3 owns the versioned key and its cacheability policy."""

import re

from prometheus_client import Counter
from pydantic import ValidationError
from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from common.contracts.core import Verdict
from common.contracts.profile import CachedVerdict
from common.service import ApiError
from profile_service.services import ProfileService, conflict, owner
from profile_service.settings import ProfileSettings

CACHE = Counter("ideaval_profile_verdict_cache_total", "Verdict cache reads", ["outcome"])


class VerdictCache:
    def __init__(self, settings: ProfileSettings) -> None:
        retry = Retry(NoBackoff(), 0)
        self.ttl = settings.cache_ttl_s
        self.client = (
            Redis.from_url(
                settings.redis_url.get_secret_value(),
                socket_connect_timeout=1,
                socket_timeout=1,
                retry=retry,
            )
            if settings.redis_url
            else Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                password=settings.redis_password.get_secret_value()
                if settings.redis_password
                else None,
                socket_connect_timeout=1,
                socket_timeout=1,
                retry=retry,
            )
            if settings.redis_host
            else None
        )

    def ready(self) -> bool:
        return self.client is not None and bool(self.client.ping())

    @staticmethod
    def key(key: str) -> str:
        uid = owner()
        if not re.fullmatch(r"cache:verdict:[0-9a-f]{64}", key):
            raise ApiError(422, "INVALID_CACHE_KEY", "Expected an M3 verdict key")
        return f"cache:verdict:{uid}:{key.rsplit(':', 1)[1]}"

    def get(self, key: str) -> CachedVerdict:
        storage_key = self.key(key)
        try:
            if self.client is None:
                raise RedisError
            payload = self.client.get(storage_key)
            verdict = (
                Verdict.model_validate_json(payload) if isinstance(payload, (bytes, str)) else None
            )
        except RedisError:
            CACHE.labels("unavailable").inc()
            raise ApiError(503, "CACHE_UNAVAILABLE", "Verdict cache unavailable") from None
        except ValidationError:
            verdict = None
        CACHE.labels("hit" if verdict else "miss").inc()
        return CachedVerdict(hit=verdict is not None, verdict=verdict)

    def put(self, service: ProfileService, key: str, verdict: Verdict) -> None:
        storage_key = self.key(key)
        run = service.run(verdict.run_id)
        stored = service.verdict_from_run(verdict.run_id)
        if (
            stored.verdict != verdict
            or verdict.from_cache
            or run.parent_run_id
            or run.state.get("degraded")
        ):
            raise conflict("Verdict is not eligible for the cache")
        try:
            if self.client is None:
                raise RedisError
            self.client.set(storage_key, verdict.model_dump_json(), ex=self.ttl)
        except RedisError:
            raise ApiError(503, "CACHE_UNAVAILABLE", "Verdict cache unavailable") from None
