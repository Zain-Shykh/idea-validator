"""Contract checks for the A4 KB entry points that do not need Postgres."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from common.contracts.kb import RawItem
from kb.main import build_app
from kb.records import prepare
from kb.settings import Settings


def test_idea_card_preserves_original_url_and_scout_times() -> None:
    fetched = datetime(2026, 11, 29, tzinfo=UTC)
    published = "2026-10-01T12:00:00+00:00"
    url = "https://github.com/example/project/issues/2?utm_source=scout"
    item = RawItem(
        source="github",
        external_id="issue:2",
        url=url,
        fetched_at=fetched,
        payload={"kind": "issue", "title": "An issue", "published_at": published},
    )
    prepared = prepare(item)
    assert prepared is not None
    canonical, _, card = prepared
    assert canonical == "https://github.com/example/project/issues/2"
    assert card.url == url
    assert card.fetched_at == fetched
    assert card.published_at == datetime.fromisoformat(published)
    assert card.niche_tags == ["complaint"]

    undated = prepare(item.model_copy(update={"payload": {"title": "An undated issue"}}))
    assert undated is not None
    assert undated[2].id == card.id
    assert undated[2].published_at is None


def test_evidence_lookup_limit_and_a1_fixture_behavior() -> None:
    client = TestClient(build_app(Settings(fixture=True)))
    ids = [f"card_fixture#c{index}" for index in range(1_000)]
    response = client.post("/evidence", json={"ids": ids})
    assert response.status_code == 200
    assert response.json() == {"items": [], "missing": ids}

    response = client.post("/evidence", json={"ids": [*ids, "card_extra#c0"]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "TOO_MANY_IDS"


def test_only_ask_hn_posts_are_complaints_on_hacker_news() -> None:
    def tags(title: str) -> list[str]:
        item = RawItem(
            source="hackernews", external_id="12", url="https://news.ycombinator.com/item?id=12",
            payload={"kind": "story", "title": title},
            fetched_at=datetime(2026, 11, 29, tzinfo=UTC),
        )  # fmt: skip
        prepared = prepare(item)
        assert prepared and prepared[0].endswith("item?id=12")  # the id survives canonicalising
        return prepared[2].niche_tags

    assert tags("Ask HN: How do you share notes?") == ["complaint"]
    assert tags("Show HN: Notes") == []
