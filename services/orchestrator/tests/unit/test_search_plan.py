"""Z13: the deep search asks with planned words, and works without a plan."""

from orchestrator_factories import Orchestrator, Stack, error

from common.contracts.agents import SearchPlan
from common.contracts.scouts import ScoutRequest


async def searched(stack: Stack) -> ScoutRequest:
    stack.n_sources = 1  # too few complaints: M3 searches once
    m3 = Orchestrator(stack)
    await m3.run()
    (scout,) = stack.sent("scouts/scout", ScoutRequest)
    return scout


async def test_planned_words_and_sites_are_searched() -> None:
    stack = Stack()
    stack.search_plan = SearchPlan(queries=["lost flashcards"], sites=["academia"])
    scout = await searched(stack)
    assert scout.queries == ["lost flashcards"] and scout.sites == ["academia"]
    assert "stackexchange" in scout.sources


async def test_title_words_are_used_without_a_plan() -> None:
    stack = Stack()
    stack.overrides[("validators", "/search-plan")] = lambda _: error(503, "NOT_READY")
    scout = await searched(stack)
    assert scout.queries[0] == "Flashcards lecture" and scout.sites == []
