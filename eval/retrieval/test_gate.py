import json

import pytest

from eval.retrieval.gate import main, regressions


@pytest.mark.parametrize(
    ("recall", "mrr", "expected"),
    [
        (0.68, 0.58, set()),
        (0.71, 0.61, set()),
        (0.679, 0.60, {"recall@5"}),
        (0.70, 0.579, {"mrr"}),
        (0.60, 0.50, {"recall@5", "mrr"}),
    ],
)
def test_gate_applies_strict_drop_limit(recall, mrr, expected) -> None:
    baseline = {"eligible_queries": 1, "macro": {"rrf_minilm": {"recall@5": 0.7, "mrr": 0.6}}}
    current = {"eligible_queries": 1, "macro": {"rrf_minilm": {"recall@5": recall, "mrr": mrr}}}
    assert set(regressions(baseline, current)) == expected


def test_gate_exit_codes_and_empty_input(tmp_path, monkeypatch) -> None:
    base = tmp_path / "base.json"
    current = tmp_path / "current.json"
    data = {"eligible_queries": 1, "macro": {"rrf_minilm": {"recall@5": 0.7, "mrr": 0.6}}}
    base.write_text(json.dumps(data))
    current.write_text(json.dumps(data))
    monkeypatch.setattr("sys.argv", ["gate", str(base), str(current)])
    assert main() == 0
    data["macro"]["rrf_minilm"]["mrr"] = 0.5
    current.write_text(json.dumps(data))
    assert main() == 1
    current.write_text('{"eligible_queries": 0, "macro": {}}')
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
