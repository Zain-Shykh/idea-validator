import pytest

from agentops.services.aggregate import BACKGROUND_ID


@pytest.mark.parametrize("run_id", ["scout_yc_1", "run_adhoc_1", "whatif_ab", "run_" + "0a" * 13])
def test_background_ids_are_not_runs(run_id: str) -> None:
    assert BACKGROUND_ID.match(run_id)


def test_workflow_run_ids_are_runs() -> None:
    assert not BACKGROUND_ID.match("run_01M95SR2FT179C2YPFQNH14X2J")
