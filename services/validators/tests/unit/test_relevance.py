"""Only complaints the relevance check keeps are counted or cited."""

from pathlib import Path

from validator_factories import ROOT, body, engine, llm

from common.registry import load_prompts
from validators.scorers import SCORERS
from validators.services.relevance import RelevanceJudge


def judged(*replies: str):
    prompt = load_prompts(Path(ROOT / "prompts"))["relevance"]
    return engine(relevance=RelevanceJudge(prompt, llm(*replies), 5.0, 300))


async def test_only_kept_complaints_count() -> None:
    demand = SCORERS["demand"]
    one = await demand(judged('{"relevant": [1, 99, 0]}'), body("symptom_bot"))
    assert (one.gate_inputs.n_sources, one.gate_inputs.n_platforms) == (1, 1)
    assert len(one.scores[0].evidence_ids) == 1


async def test_nothing_relevant_counts_nothing() -> None:
    response = await SCORERS["demand"](judged('{"relevant": []}'), body("symptom_bot"))
    assert (response.gate_inputs.n_sources, response.gate_inputs.n_platforms) == (0, 0)


async def test_a_failed_check_is_a_failure_not_missing_evidence() -> None:
    response = await SCORERS["demand"](judged("no", "no", "no"), body("symptom_bot"))
    (score,) = response.scores
    assert score.reason.startswith("scoring failed: relevance") and score.score is None
    assert response.gate_inputs.n_sources is None


async def test_complaints_are_searched_site_by_site() -> None:
    """One site's many posts must not push the other sites out of the results (VE-4a)."""
    built = engine()
    await built.retrieve(body(), "flashcards lecture slides", complaints_only=True)
    asked = [q.filters.sources for q in built.kb.queries]  # type: ignore[attr-defined]
    assert asked == [["hackernews"], ["github"], ["stackexchange"]]
