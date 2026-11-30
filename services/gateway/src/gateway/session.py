"""JWT verification and shared fixed-window limits."""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from common.service import ApiError

ISSUER = "idea-validator-gateway"
AUDIENCE = "idea-validator"
WINDOW = 60
COUNTER = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


class RateLimited(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after


@dataclass(frozen=True)
class Session:
    user_id: str
    expires_at: int


class Sessions:
    def __init__(self, key: str, minutes: int) -> None:
        self.key = key
        self.lifetime = timedelta(minutes=minutes)

    def issue(self, user_id: str) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": user_id,
                "iat": now,
                "exp": now + self.lifetime,
                "iss": ISSUER,
                "aud": AUDIENCE,
            },
            self.key,
            algorithm="HS256",
        )

    def authenticate(self, request: Request) -> Session:
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 4096:
            raise ApiError(401, "UNAUTHORIZED", "A valid bearer token is required")
        try:
            claims = jwt.decode(
                token, self.key, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
                options={"require": ["sub", "iat", "exp", "iss", "aud"]},
            )  # fmt: skip
            return Session(str(UUID(claims["sub"])), int(claims["exp"]))
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            raise ApiError(401, "UNAUTHORIZED", "A valid bearer token is required") from None


async def limit(redis: Redis, subject: str, scope: str, maximum: int) -> None:
    digest = hashlib.sha256(subject.encode()).hexdigest()
    try:
        count, ttl = await redis.eval(COUNTER, 1, f"rl:api:{digest}:{scope}", WINDOW)
    except RedisError:
        raise ApiError(503, "DEPENDENCY_UNAVAILABLE", "Rate limiter unavailable") from None
    if count > maximum:
        raise RateLimited(max(1, ttl))
