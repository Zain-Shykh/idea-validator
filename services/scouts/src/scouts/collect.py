"""Shared bounded collection from the internal Tools service."""

import asyncio
import json
from collections import Counter, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import monotonic
from typing import Any

import httpx
import yaml
from pydantic import Field, ValidationError
from pydantic_settings import SettingsConfigDict

from common.context import outgoing_headers, safe_id
from common.contracts.kb import IngestResponse, RawItem
from common.contracts.scouts import ScoutRequest, ScoutResponse
from common.contracts.tools import FetchRequest, FetchResponse
from common.http import ServiceClient, ServiceError
from common.service import ApiError
from common.settings import ServiceSettings
from scouts.connectors import (
    SOURCES,
    Page,
    Provenance,
    ScoutPolicy,
    Source,
    make_plan,
    normalise,
    page_items,
    public_url,
)

MAX_PAGES = 20  # A2 uses the smallest configured workflow limit.
DEADLINE_SECONDS = 100  # M3's peer timeout is 120s; leave room for one publish.
RETRY_WAIT_MAX = 2
BACKOFF_WAIT_MAX = 15  # a longer Stack Exchange backoff ends that source for now
CIRCUIT_SECONDS = 300


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="SCOUTS_", populate_by_name=True)
    tools_url: str | None = Field(default=None, validation_alias="TOOLS_URL")
    kb_url: str | None = Field(default=None, validation_alias="KB_URL")
    source_config: Path = Path("config/sources.yaml")
    publish_enabled: bool = False
    publish_timeout_s: float = Field(default=40, gt=0, le=1800)


def endpoint(value: str | None) -> str | None:
    if value is None:
        return None
    url = httpx.URL(value)
    if (
        url.scheme not in {"http", "https"} or not url.host or url.userinfo
        or url.path != "/" or url.query or url.fragment
    ):  # fmt: skip
        raise ValueError("Set an internal service base URL without a path or credentials")
    return str(url)


def retry_delay(headers: httpx.Headers, data: object) -> float | None:
    value = headers.get("Retry-After")
    if value:
        if value.isascii() and value.isdecimal() and len(value) < 12:
            return float(value)
        try:
            when = parsedate_to_datetime(value)
            if when.tzinfo is not None:
                return max(0.0, (when - datetime.now(UTC)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return None
    if isinstance(data, dict):
        error = data.get("error")
        details = error.get("details") if isinstance(error, dict) else None
        delay = details.get("retry_after_s") if isinstance(details, dict) else None
        if type(delay) is int and 0 <= delay < 10**10:
            return float(delay)
    return None


class FetchFailed(Exception):
    def __init__(self, status: int, delay: float | None = None) -> None:
        self.status = status
        self.delay = delay


@dataclass
class Report:
    fetched: int = 0
    attempts: int = 0
    dropped: int = 0
    duplicates: int = 0
    records: list[RawItem] = field(default_factory=list)
    errors: Counter[str] = field(default_factory=Counter)
    budget_stopped: bool = False
    receiver: str = "disabled"
    receiver_status: int | None = None
    ingest: IngestResponse | None = None

    @property
    def outcome(self) -> str:
        if self.budget_stopped:
            return "budget-stopped"
        if self.errors or self.dropped or self.receiver == "unavailable":
            return "partial"
        return "complete"

    def response(self) -> ScoutResponse:
        return ScoutResponse(
            fetched=self.fetched, ingested_card_ids=self.ingest.card_ids if self.ingest else []
        )

    def summary(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome, "fetched": self.fetched, "attempts": self.attempts,
            "collected": len(self.records), "dropped": self.dropped, "duplicates": self.duplicates,
            "errors": dict(self.errors), "receiver": self.receiver,
            "receiver_status": self.receiver_status,
            "added": self.ingest.added if self.ingest else 0,
            "ingested_card_ids": self.response().ingested_card_ids,
        }  # fmt: skip


class Collector:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        receiver_transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        config = yaml.safe_load(settings.source_config.read_text())
        self.policy = ScoutPolicy.model_validate(config["scouts"])
        self.rpm = {
            item["host"]: int(item["rpm"])
            for values in config["sources"].values()
            for item in values
        }
        if any(value < 1 for value in self.rpm.values()):
            raise ValueError("Source RPM must be positive")
        tools_url = endpoint(settings.tools_url)
        kb_url = endpoint(settings.kb_url) if settings.publish_enabled else None
        if settings.publish_enabled and not kb_url:
            raise ValueError("KB_URL is required when Scout publication is enabled")
        self.tools = (
            httpx.AsyncClient(
                base_url=tools_url, timeout=httpx.Timeout(42, connect=3), transport=transport,
                follow_redirects=False, trust_env=False,
            ) if tools_url else None
        )  # fmt: skip
        self.receiver = (
            ServiceClient(
                kb_url, timeout=httpx.Timeout(settings.publish_timeout_s, connect=3),
                transport=receiver_transport or httpx.AsyncHTTPTransport(trust_env=False),
            )
            if kb_url else None
        )  # fmt: skip
        self.sleep = sleep
        self.host_locks = {host: asyncio.Lock() for host in self.rpm}
        self.next_request: dict[str, float] = {}
        self.failures: Counter[Source] = Counter()
        self.closed_until: dict[Source, float] = {}
        self.deferred_until: dict[Source, float] = {}

    async def aclose(self) -> None:
        if self.tools:
            await self.tools.aclose()
        if self.receiver:
            await self.receiver.aclose()

    async def fetch(self, page: Page, run_id: str) -> tuple[FetchResponse, Provenance]:
        assert self.tools is not None
        host = httpx.URL(page.url).host
        async with self.host_locks[host]:
            delay = self.next_request.get(host, 0) - monotonic()
            if delay > 0:
                await self.sleep(delay)
            self.next_request[host] = monotonic() + 60 / self.rpm[host] + 0.2
        body = FetchRequest(
            url=page.url, connector=page.source, mode="json", run_id=run_id,
            max_bytes=self.policy.limits(page.source).max_bytes,
        )  # fmt: skip
        try:
            response = await self.tools.post(
                "/fetch", json=body.model_dump(mode="json"), headers=outgoing_headers()
            )
        except httpx.TimeoutException:
            raise FetchFailed(504) from None
        except httpx.HTTPError:
            raise FetchFailed(502) from None
        if response.status_code != 200:
            hint = None
            if response.status_code == 429:
                try:
                    hint = retry_delay(response.headers, response.json())
                except (ValueError, RecursionError):
                    hint = retry_delay(response.headers, None)
            raise FetchFailed(response.status_code, hint)
        try:
            fetched = FetchResponse.model_validate_json(response.content)
        except ValidationError:
            raise FetchFailed(502) from None
        if fetched.status != 200 or not fetched.sanitised or fetched.fetched_at.tzinfo is None:
            raise FetchFailed(502)
        location = public_url(response.headers.get("Content-Location"))
        if location:
            final = httpx.URL(location)
            if final.scheme != "https" or final.host != host or final.port not in (None, 443):
                location = None
        return fetched, Provenance(fetched.fetched_at, location, fetched.injection_flags)

    def technical_failure(self, source: Source) -> bool:
        self.failures[source] += 1
        if self.failures[source] < 5:
            return False
        self.closed_until[source] = monotonic() + CIRCUIT_SECONDS
        self.failures[source] = 0
        return True

    async def collect(
        self,
        request: ScoutRequest,
        *,
        scheduled: bool = False,
        since: date | None = None,
        batches: list[str] | None = None,
    ) -> Report:
        if not self.tools:
            raise ApiError(503, "TOOLS_UNCONFIGURED", "Configure the internal TOOLS_URL")
        if safe_id(request.run_id) is None:
            raise ApiError(422, "INVALID_RUN_ID", "Use a valid run identifier")
        if len(request.queries) > 8 or any(len(query) > 500 for query in request.queries):
            raise ApiError(422, "INVALID_QUERY", "Scout accepts at most eight short queries")
        supplied = list(dict.fromkeys(request.sources))
        available: dict[str, Source] = {source: source for source in SOURCES}
        if set(supplied) - available.keys():
            raise ApiError(422, "UNSUPPORTED_SOURCE", "Use hackernews, github, yc or stackexchange")
        selected = [available[source] for source in supplied]
        try:
            cursors = deque(
                (source, deque(make_plan(
                    source, request.queries, self.policy, scheduled=scheduled,
                    since=since, batches=batches, sites=request.sites,
                    complaints_only=request.complaints_only,
                )))
                for source in selected
            )  # fmt: skip
        except ValueError:
            raise ApiError(422, "INVALID_BATCH", "Use valid YC batch slugs") from None

        report = Report(receiver="no-records" if self.receiver else "disabled")
        per_source: Counter[Source] = Counter()
        finished: set[tuple[Source, str]] = set()
        retried: set[Source] = set()
        seen: set[tuple[str, str]] = set()
        budget = min(request.page_budget, MAX_PAGES)
        try:
            collection_deadline = 70 if self.receiver and not scheduled else DEADLINE_SECONDS
            async with asyncio.timeout(collection_deadline):
                while cursors and report.attempts < budget:
                    source, pages = cursors.popleft()
                    limit = self.policy.limits(source)
                    if per_source[source] >= limit.pages:
                        continue
                    if self.closed_until.get(source, 0) > monotonic():
                        report.errors[f"{source}:circuit-open"] += 1
                        continue
                    if self.deferred_until.get(source, 0) > monotonic():
                        report.errors[f"{source}:deferred"] += 1
                        continue
                    while pages and (source, pages[0].series) in finished:
                        pages.popleft()
                    if not pages:
                        continue
                    page = pages.popleft()
                    cursors.append((source, pages))
                    per_source[source] += 1
                    report.attempts += 1
                    try:
                        fetched, provenance = await self.fetch(page, request.run_id)
                    except FetchFailed as failure:
                        report.errors[f"{source}:{failure.status}"] += 1
                        if failure.status == 402:
                            report.budget_stopped = True
                            break
                        if failure.status == 429:
                            hint = failure.delay
                            if (
                                hint is not None
                                and hint <= RETRY_WAIT_MAX
                                and source not in retried
                            ):
                                retried.add(source)
                                await self.sleep(hint)
                                pages.appendleft(page)
                            else:
                                self.deferred_until[source] = monotonic() + (hint or 60)
                                pages.clear()
                        elif failure.status in {403, 451} or self.technical_failure(source):
                            pages.clear()
                        continue

                    report.fetched += 1
                    try:
                        data = json.loads(fetched.content)
                        rows, more = page_items(page, data, limit.records_per_page)
                    except (ValueError, TypeError, RecursionError):
                        report.errors[f"{source}:invalid-page"] += 1
                        if self.technical_failure(source):
                            pages.clear()
                        continue
                    self.failures[source] = 0
                    # Stack Exchange asks callers to wait; the next fetch of that host does
                    backoff = data.get("backoff") if source == "stackexchange" else None
                    if type(backoff) is int and backoff > 0:
                        backoff = min(backoff, CIRCUIT_SECONDS)  # a source value: bounded
                        if backoff > BACKOFF_WAIT_MAX:
                            self.deferred_until[source] = monotonic() + backoff
                            pages.clear()
                        else:
                            host = httpx.URL(page.url).host
                            self.next_request[host] = monotonic() + backoff
                    if not more:
                        finished.add((source, page.series))
                    report.dropped += max(0, len(rows) - limit.records_per_page)
                    for row in rows[: limit.records_per_page]:
                        record = normalise(page, row, provenance)
                        if record is None:
                            report.dropped += 1
                            continue
                        if source == "yc" and since is not None:
                            published = record.payload.get("published_at")
                            if not isinstance(published, str) or published[:10] < since.isoformat():
                                continue
                        key = (record.source, record.external_id)
                        if key in seen:
                            report.duplicates += 1
                            continue
                        seen.add(key)
                        report.records.append(record)
        except TimeoutError:
            report.errors["deadline"] += 1

        if self.receiver and report.records:
            await self.publish(request.run_id, report)
        return report

    async def publish(self, run_id: str, report: Report) -> None:
        assert self.receiver is not None
        try:
            report.ingest = await self.receiver.request(
                "POST", "/ingest", body=report.records, response_model=IngestResponse,
                retry=False, idempotency_key=f"scout:{run_id}",
            )  # fmt: skip
        except ServiceError as exc:
            report.receiver = "unavailable"
            report.receiver_status = exc.status
        else:
            report.receiver = "accepted"
