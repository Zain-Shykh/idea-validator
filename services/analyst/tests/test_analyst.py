from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient

from analyst.compute import Card, build, gap_groups, months, series_for, shares, trend
from analyst.main import build_app
from analyst.store import Settings
from common.service import ApiError


def test_months_and_provenance_keep_zeroes_and_skip_partial_month() -> None:
    as_of = date(2026, 11, 29)
    card = Card(
        "card_a",
        "Backup",
        "Backup software",
        False,
        [1, 0],
        (
            ("github", "repo", date(2026, 10, 1)),
            ("hackernews", "story", date(2026, 10, 2)),
            ("hackernews", "story", as_of),
        ),
    )
    assert months(as_of)[0] == "2025-11"
    series = series_for("niche_a", [card], as_of).series
    assert len(series) == 12 and series[-1].month == "2026-10"
    assert (series[-1].launches, series[-1].mentions) == (1, 1)
    assert not any(point.launches + point.mentions for point in series[:-1])


@pytest.mark.parametrize(
    ("values", "size", "label"),
    [
        ([1] * 12, 5, "flat"),
        ([1] * 12, 10, "saturated"),
        (list(range(1, 13)), 10, "rising"),
        ([0] * 11 + [100], 10, "flat"),
        (list(range(29, 52, 2)), 5, "flat"),
        (list(range(89, 112, 2)), 10, "saturated"),
    ],
)
def test_trend_thresholds_and_sparse_history(values, size, label) -> None:
    assert trend(values, size, 10)[1] == label


def test_gap_provenance_and_repeatability() -> None:
    cards = [
        Card("card_a", "Missing alerts", "Failed jobs need alerts", True, [1, 0], ()),
        Card("card_b", "Backup product", "Backup workflow", False, [0, 1], ()),
        Card("card_c", "Backup limits", "Known limitations", True, [0, 1], ()),
    ]
    gaps = gap_groups("niche_a", cards, np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 1.0]]))
    assert len(gaps) == 1 and gaps[0].evidence_ids == ["card_a#c0"]
    assert gaps[0].score == 1
    assert gap_groups("niche_a", cards[:1], np.array([[1.0, 0.0]])) == []
    as_of = date(2026, 11, 29)
    assert build(cards, as_of) == build(cards[::-1], as_of)


def test_unconfigured_service_is_unready_and_fixture_is_empty() -> None:
    with TestClient(build_app(Settings(postgres_host=None, database_url=None))) as unavailable:
        assert unavailable.get("/ready").status_code == 503
    with TestClient(build_app(Settings(fixture=True))) as client:
        assert client.get("/ready").status_code == 200
        assert client.get("/gaps").json() == {"gaps": []}


def test_last_snapshot_is_served_when_the_kb_has_moved_on() -> None:
    from unittest.mock import MagicMock

    from analyst.store import Store

    store = Store.__new__(Store)
    store.engine = MagicMock()
    conn = store.engine.connect.return_value.__enter__.return_value
    conn.scalar.side_effect = ["analyst.snapshot", {"niches": {}, "kb_version": "kb-1"}]
    assert store.read()["kb_version"] == "kb-1"
    conn.scalar.side_effect = ["analyst.snapshot", None]
    with pytest.raises(ApiError, match="No Analyst snapshot"):
        store.read()


@pytest.mark.integration
def test_failed_recompute_retains_published_snapshot(monkeypatch) -> None:
    import os

    from sqlalchemy.engine import make_url

    from analyst import store as module

    url = os.environ.get("A6_TEST_DATABASE_URL")
    if not url:
        pytest.skip("A6_TEST_DATABASE_URL is unset")
    database = make_url(url)
    assert database.database == "a4_seed_test"
    store = module.Store(database)
    try:
        previous = store.read()

        def fail(*_):
            raise ValueError("fixture failed before publication")

        monkeypatch.setattr(module, "build", fail)
        with pytest.raises(ValueError, match="before publication"):
            store.recompute(date(2026, 11, 29))
        assert store.read() == previous
    finally:
        store.engine.dispose()


def test_a_niche_that_only_grows_with_the_collection_is_not_rising() -> None:
    totals = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
    steady = [t // 10 for t in totals]
    assert trend(steady, 5, 10)[1] == "rising"  # raw counts mislead
    assert trend(shares(steady, totals), 5, 10)[1] == "flat"
    faster = [i * i for i in range(12)]
    assert trend(shares(faster, totals), 5, 10)[1] == "rising"
