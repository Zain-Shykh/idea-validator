"""Z13: runs that planned a deep search replay with no differences."""

import pytest
from orchestrator_factories import Orchestrator, Stack, error
from test_replay import again, assert_same, offline, records_of  # noqa: F401  (fixture)

from common.contracts.agents import SearchPlan


@pytest.mark.parametrize("fails", [False, True])
async def test_a_planned_deep_search_replays(offline: None, fails: bool) -> None:  # noqa: F811
    stack = Stack()
    stack.n_sources = 1
    stack.search_plan = SearchPlan(queries=["lost notes"], sites=["academia"])
    if fails:
        stack.overrides[("validators", "/search-plan")] = lambda _: error(503, "NOT_READY")
    m3 = Orchestrator(stack)
    run_id = await m3.run()
    assert "/scout" in stack.paths("scouts")

    assert_same(await again(records_of(m3, run_id), run_id))
