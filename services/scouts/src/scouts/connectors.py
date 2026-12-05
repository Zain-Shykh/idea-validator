"""Public source plans and normalization into the shared A4 RawItem contract."""

import ipaddress
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from common.contracts.kb import RawItem

type Source = Literal["hackernews", "github", "yc", "stackexchange"]
SOURCES: tuple[Source, ...] = ("hackernews", "github", "yc", "stackexchange")
BATCH = re.compile(r"[a-z0-9-]{1,40}")


class Limit(BaseModel):
    pages: int = Field(ge=1, le=20)
    records_per_page: int = Field(ge=1, le=500)
    max_bytes: int = Field(ge=1, le=4_000_000)


class ScoutPolicy(BaseModel):
    hackernews: Limit
    github: Limit
    yc: Limit
    stackexchange: Limit
    yc_batches: list[str] = Field(min_length=1, max_length=8)
    stackexchange_sites: list[str] = Field(min_length=1)

    def limits(self, source: Source) -> Limit:
        return {
            "hackernews": self.hackernews,
            "github": self.github,
            "yc": self.yc,
            "stackexchange": self.stackexchange,
        }[source]


@dataclass(frozen=True)
class Page:
    source: Source
    kind: str
    url: str
    series: str
    index: int


def make_plan(
    source: Source,
    queries: list[str],
    policy: ScoutPolicy,
    *,
    scheduled: bool = False,
    since: date | None = None,
    batches: list[str] | None = None,
    sites: list[str] | None = None,
    complaints_only: bool = False,
) -> list[Page]:
    limit = policy.limits(source)
    pages: list[Page] = []
    if source == "yc":
        selected = list(dict.fromkeys(batches if batches is not None else policy.yc_batches))
        if not selected or any(BATCH.fullmatch(batch) is None for batch in selected):
            raise ValueError("Invalid YC batch slug")
        return [
            Page(source, "company", f"https://yc-oss.github.io/api/batches/{batch}.json", batch, 0)
            for batch in selected
        ][: limit.pages]
    if source == "stackexchange":
        # one site per request; only sites on our list, never a caller-made host
        known = policy.stackexchange_sites
        chosen = [s for s in dict.fromkeys(sites or []) if s in known] or known[:3]
        for index in range(limit.pages):
            for query in queries:
                for site in chosen:
                    asked: dict[str, str | int] = {
                        "q": " ".join(re.findall(r"[\w-]+", query)[:12]),
                        "site": site,
                        "sort": "relevance",
                        "page": index + 1,
                        "pagesize": min(limit.records_per_page, 100),
                    }
                    url = httpx.URL(
                        "https://api.stackexchange.com/2.3/search/excerpts", params=asked
                    )
                    pages.append(Page(source, "question", str(url), f"{site}:{query}", index))
        return pages
    for index in range(limit.pages):
        for query in queries:
            if source == "hackernews":
                # Ask HN posts are the complaint source on this platform (architecture, M7-4)
                product = () if complaints_only else ("show_hn" if scheduled else "story",)
                for tag in (*product, "ask_hn"):
                    params: dict[str, str | int] = {
                        "query": "" if scheduled else query,
                        "tags": tag,
                        "page": index,
                        "hitsPerPage": min(limit.records_per_page, 100),
                    }
                    if since is not None:
                        stamp = int(
                            datetime(since.year, since.month, since.day, tzinfo=UTC).timestamp()
                        )
                        params["numericFilters"] = f"created_at_i>={stamp}"
                    path = (
                        "search_by_date" if scheduled else "search"
                    )  # on demand: best match first
                    url = httpx.URL(f"https://hn.algolia.com/api/v1/{path}", params=params)
                    # its own series: one tag running out of pages must not stop the other
                    pages.append(Page(source, "story", str(url), f"{tag}:{query}", index))
            else:
                words = " ".join(re.findall(r"[\w-]+", query)[:12])
                variants = (
                    ("repo", "repositories", "topic:developer-tools" if scheduled else words,
                     "in:name,description"),
                    ("issue", "issues", "" if scheduled else words, "is:issue label:enhancement"),
                )  # fmt: skip
                for kind, path, terms, scope in variants:
                    if complaints_only and kind == "repo":
                        continue
                    qualifiers = [terms, scope]
                    if since is not None:
                        qualifiers.append(f"created:>={since.isoformat()}")
                    url = httpx.URL(f"https://api.github.com/search/{path}", params={
                        "q": " ".join(filter(None, qualifiers)), "sort": "updated", "order": "desc",
                        "per_page": min(limit.records_per_page, 100), "page": index + 1,
                    })  # fmt: skip
                    pages.append(Page(source, kind, str(url), f"{kind}:{query}", index))
            if scheduled:
                break
    return pages


def page_items(page: Page, data: object, per_page: int) -> tuple[list[object], bool]:
    if page.source == "yc":
        if not isinstance(data, list):
            raise ValueError("YC expected an array")
        return data, False
    if not isinstance(data, dict):
        raise ValueError("Expected a search object")
    rows = data.get("hits" if page.source == "hackernews" else "items")
    if not isinstance(rows, list):
        raise ValueError("Expected a search results array")
    if page.source == "hackernews" and type(data.get("nbPages")) is int:
        return rows, page.index + 1 < data["nbPages"]
    if page.source == "stackexchange" and type(data.get("has_more")) is bool:
        return rows, data["has_more"]
    if page.source == "github" and type(data.get("total_count")) is int:
        return rows, (page.index + 1) * per_page < min(data["total_count"], 1000)
    return rows, len(rows) >= per_page


def text(value: Any, limit: int) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def public_url(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) > 4096:
        return None
    try:
        parsed = httpx.URL(value)
    except (httpx.InvalidURL, ValueError):
        return None
    host = parsed.host.lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or parsed.userinfo or not host:
        return None
    if any(ord(c) < 33 or c == "\\" for c in value):
        return None
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return (
            value
            if "." in host and not host.endswith((".localhost", ".local", ".internal"))
            else None
        )
    return value if address.is_global and not address.is_multicast else None


def date_value(value: Any) -> str | None:
    try:
        if type(value) is int and value > 0:
            return datetime.fromtimestamp(value, UTC).isoformat()
        if isinstance(value, str):
            if len(value) == 10:
                return date.fromisoformat(value).isoformat()
            parsed = datetime.fromisoformat(value)
            return parsed.astimezone(UTC).isoformat() if parsed.tzinfo else None
    except (ValueError, OSError, OverflowError):
        return None
    return None


@dataclass(frozen=True)
class Provenance:
    fetched_at: datetime
    content_location: str | None
    injection_flags: int


def normalise(page: Page, item: object, provenance: Provenance) -> RawItem | None:
    if not isinstance(item, dict):
        return None
    id_field = {"hackernews": "objectID", "stackexchange": "question_id"}.get(page.source, "id")
    key = item.get(id_field)
    if type(key) is int and 0 < key < 10**20:
        key = str(key)
    if not isinstance(key, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", key):
        return None
    website = None
    if page.source == "hackernews":
        title = text(item.get("title"), 200)
        excerpt = text(item.get("story_text"), 4000)
        url = public_url(item.get("url"))
        if url is None and title.casefold().startswith("ask hn:"):  # a text post has no link
            url = f"https://news.ycombinator.com/item?id={key}"
        published = date_value(item.get("created_at")) or date_value(item.get("created_at_i"))
    elif page.source == "stackexchange":
        if item.get("item_type") != "question":
            return None
        site = httpx.URL(page.url).params["site"]
        title = text(item.get("title"), 200)
        excerpt = text(item.get("body"), 4000)
        url = f"https://{site}.stackexchange.com/q/{key}"
        key = f"{site}:{key}"  # ids are only unique within a site
        published = date_value(item.get("creation_date"))
    elif page.source == "github":
        repo = page.kind == "repo"
        if (repo and item.get("private") is not False) or (not repo and "pull_request" in item):
            return None
        key = f"{page.kind}:{key}"
        title = text(item.get("full_name" if repo else "title"), 200)
        excerpt = text(item.get("description" if repo else "body"), 4000)
        url = public_url(item.get("html_url"))
        if url is not None and httpx.URL(url).host != "github.com":
            return None
        published = date_value(item.get("created_at"))
    else:
        title = text(item.get("name"), 200)
        excerpt = text(item.get("long_description"), 4000) or text(item.get("one_liner"), 4000)
        website = public_url(item.get("website"))
        url = public_url(item.get("url")) or website
        published = date_value(item.get("launched_at"))
    if not title or url is None:
        return None
    payload: dict[str, Any] = {
        "kind": page.kind,
        "title": title,
        "text": excerpt,
        "provenance": {
            "requested_url": page.url,
            "content_location": provenance.content_location,
            "injection_flags": provenance.injection_flags,
        },
    }
    if published is not None:
        payload["published_at"] = published
    updated = date_value(item.get("updated_at"))
    if updated is not None:
        payload["updated_at"] = updated
    if website is not None:
        payload["website"] = website
    return RawItem(
        source=page.source, external_id=key, url=url, payload=payload,
        fetched_at=provenance.fetched_at,
    )  # fmt: skip
