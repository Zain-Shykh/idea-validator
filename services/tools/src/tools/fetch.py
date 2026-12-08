"""Bounded source reads and sanitisation."""

import asyncio
import json
import re
import unicodedata
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

import httpx
from protego import Protego

from common.contracts.tools import FetchRequest, FetchResponse
from common.injection import MAX_SCAN_CHARS, scan_text
from common.metrics import INJECTIONS_BLOCKED
from common.service import ApiError
from tools.policy import AGENT, MAX_BODY, PublicHttps, Source, Sources, denied
from tools.state import Cache, Charge, Ledger, Rate, WindowRate, cache_metric


class VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hidden: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "template"}:
            self.hidden.append(tag)
        elif tag in {"p", "br", "div", "li", "section", "article"} and not self.hidden:
            self.text.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        elif tag in {"p", "div", "li", "section", "article"} and not self.hidden:
            self.text.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.text.append(data)


def sanitise(raw: str, mode: str) -> tuple[str, int]:
    flags = 0

    def clean(text: str) -> str:
        nonlocal flags
        # HTML entity decoding changes literal URL query parameters such as &copy.
        visible = text
        is_url = re.fullmatch(r"https?://[^\s<>]+", text, re.IGNORECASE) is not None
        if is_url:
            try:
                is_url = bool(httpx.URL(text).host)
            except (httpx.InvalidURL, ValueError):
                is_url = False
        if not is_url:
            parser = VisibleText()
            parser.feed(text)
            parser.close()
            visible = "".join(parser.text)
        stripped = "".join(
            c for c in visible if c in "\t\n\r" or unicodedata.category(c) not in {"Cf", "Cs", "Cc"}
        )
        if stripped != visible:
            flags += 1
        # Scan the combined text for instructions split over lines. Isolate large passages.
        parts = stripped.splitlines()
        safe: list[str] = []
        for line in parts:
            if len(line) > MAX_SCAN_CHARS or scan_text(line):
                flags += 1
            elif safe and scan_text("\n".join(safe[-8:])[-256:] + "\n" + line[:256]):
                flags += 1
                safe.append("")
            else:
                safe.append(line)
        result = "\n".join(safe)
        # Fail closed on a directive that only matches after folding multiple lines.
        if len(result) <= MAX_SCAN_CHARS and scan_text(result):
            flags += 1
            return ""
        return result

    def clean_json(value: Any) -> Any:
        if isinstance(value, str):
            return clean(value)
        if isinstance(value, list):
            return [clean_json(item) for item in value]
        if isinstance(value, dict):
            return {key: clean_json(item) for key, item in value.items() if clean(key) == key}
        return value

    try:
        result = (
            json.dumps(clean_json(json.loads(raw)), ensure_ascii=False, allow_nan=False)
            if mode == "json"
            else clean(raw)
        )
    except (ValueError, RecursionError, AssertionError):
        raise ApiError(502, "SOURCE_INVALID", "Source content could not be parsed") from None
    return result, flags


class Fetcher:
    def __init__(self, sources: Sources, http: PublicHttps, ledger: Ledger) -> None:
        self.sources = sources
        self.http = http
        self.ledger = ledger
        self.responses: Cache[tuple[FetchResponse, str]] = Cache(32, 900)
        self.robots: Cache[Protego] = Cache(8, 86_400)
        self.rate = Rate()
        self.robots_rate = Rate()
        self.hourly = {
            source.host: WindowRate(3600)
            for entries in sources.sources.values()
            for source in entries
            if source.rph is not None
        }

    async def allow_robots(self, source: Source, url: httpx.URL) -> None:
        if not source.robots:
            return
        policy = self.robots.get(source.host)
        if policy is None:
            try:
                self.robots_rate.take(source.host, source.rpm)
                status, headers, raw = await self.http.get(
                    httpx.URL(f"https://{source.host}/robots.txt"), 128_000
                )
                # no robots file: GitHub and Algolia answer 404, Stack Exchange 400 (RFC 9309)
                if status in (400, 404):
                    raw = b""
                elif status != 200 or "text/plain" not in headers.get(
                    "content-type", ""
                ):  # Firebase sends two
                    raise ValueError
                rules = raw.decode("utf-8-sig")
                if any(line.split("#", 1)[0].strip() for line in rules.splitlines()) and (
                    not re.search(r"(?im)^\s*user-agent\s*:\s*[^\s#]+", rules)
                ):
                    raise ValueError
                policy = Protego.parse(rules)
            except (ApiError, ValueError, UnicodeError) as exc:
                if isinstance(exc, ApiError) and exc.status_code == 403:
                    raise  # a refused destination is not a robots problem
                raise ApiError(
                    503, "ROBOTS_UNAVAILABLE", "Source robots policy is unavailable"
                ) from None
            self.robots.put(source.host, policy)
        if not policy.can_fetch(str(url), AGENT):
            raise ApiError(451, "ROBOTS_DISALLOWED", "Source robots policy disallows this path")

    async def fetch(self, body: FetchRequest) -> tuple[FetchResponse, str]:
        if body.max_bytes > MAX_BODY:
            raise ApiError(422, "INVALID_LIMIT", "Requested byte limit exceeds the Tools limit")
        source, url = self.sources.check(body.connector, body.url)
        await self.allow_robots(source, url)
        key = json.dumps([body.connector, str(url), body.mode, body.max_bytes, "anonymous"])
        existing = self.responses.get(key)
        cache_metric("fetch", existing is not None)
        if existing is not None:
            peer, final = self.sources.check(body.connector, existing[1])
            if final != url:
                await self.allow_robots(peer, final)
            return existing[0].model_copy(update={"from_cache": True}), existing[1]

        for attempt in range(3):
            hourly = self.hourly.get(source.host)
            if hourly is not None and source.rph is not None:
                hourly.check(source.rph)
            self.rate.take(source.host, source.rpm)
            self.ledger.reserve(body.run_id, Charge(pages=1, steps=1))
            if hourly is not None:
                hourly.record()
            status, headers, raw = await self.http.get(url, body.max_bytes)
            if status == 200:
                try:
                    content, flags = sanitise(raw.decode("utf-8"), body.mode)
                except UnicodeError:
                    raise ApiError(502, "SOURCE_INVALID", "Source content must be UTF-8") from None
                INJECTIONS_BLOCKED.labels("m5").inc(flags)
                response = FetchResponse(
                    status=200, content=content, sanitised=True, injection_flags=flags,
                    from_cache=False, fetched_at=datetime.now(UTC),
                )  # fmt: skip
                location = str(url)
                self.responses.put(key, (response, location))
                return response, location
            if status in {301, 302, 303, 307, 308}:
                location = headers.get("location")
                if not location:
                    raise denied()
                try:
                    peer, next_url = self.sources.check(body.connector, str(url.join(location)))
                except (httpx.InvalidURL, ValueError):
                    raise denied() from None
                if peer.host != source.host:
                    raise denied()
                await self.allow_robots(peer, next_url)
                url = next_url
            elif status == 429 or (status == 403 and headers.get("x-ratelimit-remaining") == "0"):
                delay = headers.get("retry-after", "")
                if delay.isascii() and delay.isdecimal() and len(delay) <= 6:
                    self.rate.defer(source.host, min(int(delay), 3600))
                raise ApiError(429, "SOURCE_THROTTLED", "Source rate limit reached")
            elif 400 <= status < 500:
                raise ApiError(status, "SOURCE_REJECTED", "Source rejected the request")
            elif status < 500:
                raise ApiError(502, "SOURCE_INVALID", "Unexpected source response")
            if attempt < 2:
                await asyncio.sleep(max(60 / source.rpm, 0.2 * 2**attempt))
        raise ApiError(502, "SOURCE_UNAVAILABLE", "Source retry or redirect limit reached")
