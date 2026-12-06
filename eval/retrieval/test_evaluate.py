import csv
import math
import os

import pytest
from pydantic import SecretStr

from common.contracts.kb import SearchRequest, SearchResult
from eval.retrieval.evaluate import METHODS, metrics, score, spreadsheet_text, unique_cards
from kb.models import OnnxModel
from kb.settings import Settings
from kb.store import Store


def test_metrics_use_unique_card_ranks_and_binary_ideal() -> None:
    measured = metrics(["other", "other", "a", "b"], {"a", "c"})
    assert measured == pytest.approx(
        {
            "recall@5": 0.5,
            "recall@10": 0.5,
            "mrr": 0.5,
            "ndcg@10": (1 / math.log2(3)) / (1 + 1 / math.log2(3)),
        }
    )
    assert metrics([], {"a"}) == {"recall@5": 0, "recall@10": 0, "mrr": 0, "ndcg@10": 0}
    assert metrics(["a"], set()) is None
    cutoffs = metrics([*(f"other{i}" for i in range(6)), "a"], {"a"})
    assert cutoffs is not None
    assert cutoffs["recall@5"] == 0 and cutoffs["recall@10"] == 1
    assert cutoffs["mrr"] == pytest.approx(1 / 7)


def test_first_chunk_wins_and_spreadsheet_formulas_are_escaped() -> None:
    first = SearchResult(
        evidence_id="card_x#c0",
        card_id="card_x",
        source="github",
        url="https://example.org",
        retrieved_at="2024-01-01",
        quote="fixture",
        score=0.5,
        card_name="Fixture",
    )
    second = first.model_copy(update={"evidence_id": "card_x#c1"})
    assert unique_cards([first, second]) == [first]
    assert spreadsheet_text("  =2+2").startswith("'")


def test_missing_labels_and_zero_relevant_are_excluded(tmp_path) -> None:
    sheet = tmp_path / "labels.csv"
    rows = [("good", "a", "1"), ("good", "b", "0"), ("partial", "a", "1"), ("none", "a", "0")]
    with sheet.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["query_id", "card_id", "relevant"])
        writer.writerows(rows)
    runs = {name: [{"card_id": "b"}, {"card_id": "a"}] for name in METHODS}
    mapping = {
        "queries": {
            "good": {"pool": ["a", "b"], "runs": runs},
            "partial": {"pool": ["a", "b"], "runs": runs},
            "none": {"pool": ["a"], "runs": runs},
            "empty": {"pool": [], "runs": runs},
        }
    }
    result = score(mapping, sheet)
    assert result["eligible_queries"] == 1
    assert result["macro"]["keyword"]["mrr"] == 0.5
    assert result["per_query"]["partial"]["status"] == "unjudged"
    assert result["per_query"]["none"]["status"] == "zero_relevant"
    assert result["per_query"]["empty"]["status"] == "empty_pool"


def test_lenient_scoring_ignores_unknown_labels_and_counts_unjudged_as_irrelevant(tmp_path) -> None:
    sheet = tmp_path / "labels.csv"
    with sheet.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["query_id", "card_id", "relevant"])
        writer.writerows([("q", "a", "1"), ("q", "gone", "1")])
    runs = {name: [{"card_id": "b"}, {"card_id": "a"}] for name in METHODS}
    mapping = {"queries": {"q": {"pool": ["a", "b"], "runs": runs}}}
    with pytest.raises(ValueError, match="Unexpected"):
        score(mapping, sheet)
    result = score(mapping, sheet, lenient=True)
    assert result["eligible_queries"] == 1
    assert result["macro"]["rrf_minilm"]["mrr"] == 0.5


@pytest.mark.integration
def test_real_filter_parity_and_production_ranking() -> None:
    db = os.environ.get("A5_TEST_DATABASE_URL")
    if not db:
        pytest.skip("A5_TEST_DATABASE_URL is not set")
    settings = Settings(database_url=SecretStr(db))
    url = settings.db_url()
    assert url is not None and url.database == "a4_seed_test"
    store = Store(url, OnnxModel(settings.model_dir))
    request = SearchRequest.model_validate(
        {
            "query": "feature request database",
            "filters": {"sources": ["github"], "niches": ["complaint"], "date_from": "2024-01-01"},
        }
    )
    try:
        version, runs = store.rankings(request)
        assert version == "kb-61" and set(runs) == set(METHODS)
        assert runs["vector"]
        for rows in runs.values():
            for row in unique_cards(rows):
                card = store.get_card(row.card_id)
                assert card.source == "github" and "complaint" in card.niche_tags
                assert (
                    card.published_at is not None and card.published_at.isoformat() >= "2024-01-01"
                )
        for rerank, method in [(False, "rrf"), (True, "rrf_minilm")]:
            actual = store.search(request.model_copy(update={"rerank": rerank}))
            assert actual.results == runs[method][: request.k]
    finally:
        store.engine.dispose()
