"""Normalize trusted Scout envelopes and preserve source provenance as data."""

import ipaddress
import json
import re
from datetime import date, datetime
from hashlib import sha1
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from common.contracts.core import IdeaCard
from common.contracts.kb import RawItem

SOURCES = {"hackernews", "github", "yc", "stackexchange"}
CONTACT = re.compile(r"\b[\w.+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", re.I)
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def canonical_url(value: str) -> str:
    if len(value) > 4096 or any(ord(char) <= 32 or char == "\\" for char in value):
        raise ValueError("Invalid public URL")
    url = urlsplit(value)
    host = (url.hostname or "").lower().rstrip(".")
    if (
        url.scheme not in {"https", "http"}
        or "." not in host
        or url.username is not None
        or host.endswith((".localhost", ".local", ".internal"))
    ):
        raise ValueError("Invalid public URL")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not address.is_global or address.is_multicast:
            raise ValueError("Invalid public URL")
    authority = f"[{host}]" if ":" in host else host
    if url.port and (url.scheme, url.port) not in {("http", 80), ("https", 443)}:
        authority += f":{url.port}"
    query = urlencode(
        sorted(
            (key, value)
            for key, value in parse_qsl(url.query, keep_blank_values=True, max_num_fields=100)
            if not key.lower().startswith("utm_") and key.lower() not in TRACKING
        )
    )
    return urlunsplit((url.scheme, authority, url.path.rstrip("/") or "/", query, ""))


def field(payload: dict, key: str, limit: int) -> str:
    value = payload.get(key)
    return value.strip()[:limit] if isinstance(value, str) else ""


def date_field(value: object) -> date | datetime | None:
    if not isinstance(value, str):
        return None
    try:
        if len(value) == 10:
            return date.fromisoformat(value)
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else None
    except ValueError:
        return None


def prepare(item: RawItem) -> tuple[str, str, IdeaCard] | None:
    if item.source not in SOURCES or len(item.external_id) > 200 or item.fetched_at.tzinfo is None:
        return None
    if CONTACT.search(item.url) or CONTACT.search(json.dumps(item.payload, ensure_ascii=False)):
        return None
    try:
        canonical = canonical_url(item.url)
    except ValueError:
        return None
    name = field(item.payload, "title", 200)
    if not name:
        return None
    body = field(item.payload, "text", 8000)
    supplied_tags = item.payload.get("niche_tags")
    tags = (
        sorted(
            {
                tag.strip()[:100]
                for tag in supplied_tags[:30]
                if isinstance(tag, str) and tag.strip()
            }
        )
        if isinstance(supplied_tags, list)
        else []
    )
    if (
        item.source == "stackexchange"
        or (item.source == "github" and item.payload.get("kind") == "issue")
        or (item.source == "hackernews" and name.casefold().startswith("ask hn:"))
    ):
        tags = sorted(set(tags) | {"complaint"})
    card = IdeaCard(
        id="card_" + sha1(canonical.encode(), usedforsecurity=False).hexdigest()[:8],
        name=name,
        summary=body[:550] or name,
        problem=field(item.payload, "problem", 2000),
        customer=field(item.payload, "customer", 2000),
        niche_tags=tags,
        source=item.source,
        url=item.url,
        published_at=date_field(item.payload.get("published_at")),
        fetched_at=item.fetched_at,
        text=body or name,
    )
    name_key = re.sub(r"\W+", "", name.casefold()) + "@" + (urlsplit(canonical).hostname or "")
    return canonical, name_key, card


def excerpts(card: IdeaCard) -> list[tuple[int, str]]:
    entries = [(0, card.name if card.name == card.summary else f"{card.name}\n{card.summary}")]
    if card.problem:
        entries.append((1, card.problem))
    if card.customer:
        entries.append((2, card.customer))
    words = (
        card.text[len(card.summary) :].split()
        if card.text.startswith(card.summary)
        else card.text.split()
    )
    if words and card.text != card.name:
        entries.extend(
            (3 + index // 300, " ".join(words[index : index + 300]))
            for index in range(0, len(words), 300)
        )
    return entries
