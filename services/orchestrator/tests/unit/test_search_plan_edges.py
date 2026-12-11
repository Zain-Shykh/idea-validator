"""Z13: the planner call under bad replies and a restart."""

import httpx
import pytest
from orchestrator_factories import Orchestrator, Stack, error
from test_resume import hang, until


@pytest.mark.parametrize(
    "reply",
    [
        lambda _: error(500, "INTERNAL_ERROR"),
        lambda _: error(404, "NOT_FOUND"),
        lambda _: httpx.Response(200, json={"queries": ["a", "b", "c"]}),
    ],
)
async def test_a_broken_planner_does_not_stop_the_search(reply) -> None:  # type: ignore[no-untyped-def]
    stack = Stack()
    stack.n_sources = 1
    stack.overrides[("validators", "/search-plan")] = reply
    m3 = Orchestrator(stack)
    run_id = await m3.run()
    assert m3.status(run_id) == "COMPLETED" and stack.paths("scouts") == ["/scout"]


async def test_restart_while_planning_still_searches() -> None:
    stack = Stack()
    stack.n_sources = 1
    stack.overrides[("validators", "/search-plan")] = hang
    first = Orchestrator(stack)
    run_id = await first.start()
    await until(lambda: "/search-plan" in stack.paths("validators"))
    await first.runner.close()

    stack.overrides.clear()
    second = Orchestrator(stack)
    await second.runner.recover()
    await second.wait(run_id)
    assert second.status(run_id) == "COMPLETED"
    assert stack.paths("scouts") == ["/scout"]  # nothing was bought before the restart
