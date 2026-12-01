"""M1 application entry point."""

import httpx
from fastapi import FastAPI
from redis.asyncio import Redis

from gateway.api.routes import build_public_app
from gateway.fixture import COOKIE
from gateway.fixture import build_app as build_fixture
from gateway.settings import GatewaySettings

__all__ = ["COOKIE", "GatewaySettings", "app", "build_app"]


def build_app(
    settings: GatewaySettings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    redis: Redis | None = None,
) -> FastAPI:
    settings = settings or GatewaySettings()
    if settings.demo_mode:
        return build_fixture(settings, transport=transport)
    return build_public_app(settings, transport=transport, redis=redis)


app = build_app()
