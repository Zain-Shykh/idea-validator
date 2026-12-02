"""Server policy and a DNS-pinned HTTPS fetch transport."""

import asyncio
import ipaddress
import logging
import re
import socket
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import httpx
import yaml
from pydantic import BaseModel, Field, field_validator

from common.service import ApiError

AGENT = "IdeaValidatorBot"
USER_AGENT = f"{AGENT}/1.0 (+https://github.com/Zain-Shykh/idea-validator)"
MAX_BODY = 4_000_000
Resolver = Callable[[str], Awaitable[list[str]]]
_QUIET: ContextVar[bool] = ContextVar("tools_quiet_http", default=False)


class QuietRequests(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not _QUIET.get()


logging.getLogger("httpx").addFilter(QuietRequests())


@contextmanager
def quiet_http() -> Iterator[None]:
    token = _QUIET.set(True)
    try:
        yield
    finally:
        _QUIET.reset(token)


class Source(BaseModel):
    host: str
    paths: list[str]
    query: set[str]
    rpm: int = Field(ge=1)
    rph: int | None = Field(default=None, ge=1)
    robots: bool


class Sources(BaseModel):
    sources: dict[str, list[Source]]

    def check(self, connector: str, value: str) -> tuple[Source, httpx.URL]:
        try:
            url = httpx.URL(value)
            raw_path = url.raw_path.split(b"?", 1)[0]
            if (
                len(value) > 4096
                or url.scheme != "https"
                or url.port not in (None, 443)
                or url.userinfo
                or url.fragment
                or "%" in raw_path.decode("ascii")
                or any(ord(c) < 33 or c == "\\" for c in value)
            ):
                raise ValueError
        except (httpx.InvalidURL, ValueError):
            raise denied() from None
        for source in self.sources.get(connector, []):
            if (
                source.host == url.host
                and any(re.fullmatch(pattern, url.path) for pattern in source.paths)
                and set(url.params) <= source.query
            ):
                return source, url
        raise denied()


class Models(BaseModel):
    aliases: dict[str, str]
    rpm: int = Field(ge=1)
    concurrency: int = Field(ge=1, le=10)

    @field_validator("aliases")
    @classmethod
    def gemini_models(cls, aliases: dict[str, str]) -> dict[str, str]:
        if not aliases or any(
            not re.fullmatch(r"gemini/gemini-[a-z0-9.-]+", model) for model in aliases.values()
        ):
            raise ValueError("Tools model aliases must use configured Gemini models")
        return aliases


def read_yaml(path: Path) -> object:
    return yaml.safe_load(path.read_text())


def denied() -> ApiError:
    return ApiError(403, "DESTINATION_DENIED", "Destination is outside the source policy")


async def resolve(host: str) -> list[str]:
    entries = await asyncio.get_running_loop().getaddrinfo(
        host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
    )
    return list(dict.fromkeys(str(entry[4][0]) for entry in entries))


class PublicHttps:
    def __init__(
        self, resolver: Resolver = resolve, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.resolver = resolver
        self.transport = transport

    async def get(self, url: httpx.URL, limit: int) -> tuple[int, httpx.Headers, bytes]:
        try:
            with quiet_http():
                return await self._get(url, limit)
        except (TimeoutError, httpx.TimeoutException):
            raise ApiError(504, "SOURCE_TIMEOUT", "Source connection timed out") from None
        except (OSError, ValueError, httpx.HTTPError):
            raise ApiError(502, "SOURCE_UNAVAILABLE", "Source connection failed") from None

    async def _get(self, url: httpx.URL, limit: int) -> tuple[int, httpx.Headers, bytes]:
        async with asyncio.timeout(8):
            ips = [ipaddress.ip_address(x) for x in await self.resolver(url.host)]
            if not ips or any(
                not ip.is_global or ip.is_multicast or ip.is_reserved
                or (isinstance(ip, ipaddress.IPv6Address) and (
                    ip.ipv4_mapped is not None or ip.sixtofour is not None
                    or ip.teredo is not None or ip.is_site_local
                    or ip in ipaddress.ip_network("64:ff9b::/96")
                ))
                for ip in ips
            ):  # fmt: skip
                raise denied()
            ip = next((v for v in ips if v.version == 4), ips[0])
            async with httpx.AsyncClient(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(5, connect=3),
            ) as client, client.stream(
                "GET", url.copy_with(host=str(ip)),
                headers={
                    "Host": url.host, "User-Agent": USER_AGENT, "Accept-Encoding": "identity",
                },
                extensions={"sni_hostname": url.host},
            ) as reply:  # fmt: skip
                if reply.status_code != 200:
                    return reply.status_code, reply.headers, b""
                if reply.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise ApiError(502, "SOURCE_ENCODING", "Unexpected source encoding")
                data = bytearray()
                async for chunk in reply.aiter_bytes():
                    if len(data) + len(chunk) > limit:
                        raise ApiError(413, "SOURCE_TOO_LARGE", "Source exceeds the byte limit")
                    data.extend(chunk)
                return reply.status_code, reply.headers, bytes(data)
