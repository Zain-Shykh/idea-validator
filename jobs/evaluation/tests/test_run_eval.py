"""``run_eval`` against the real M3 and M11 on M3's fake stack (spec Z10, A4 #3)."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx
import pytest
from orchestrator_factories import Orchestrator, Stack, error, question

import labelled
import reports
import run_eval
from common.contracts.core import VerdictRequest
from common.http import ServiceClient


def labelled_set(folder: Path, verdicts: list[str] | None, count: int = 3) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    ideas = labelled.load_ideas()[:count]
    (folder / "ideas.jsonl").write_text("".join(i.model_dump_json() + "\n" for i in ideas))
    if verdicts is not None:
        rows = "".join(f"{i.idea_id},{v},test,\n" for i, v in zip(ideas, verdicts, strict=True))
        (folder / "resolved.csv").write_text("idea_id,verdict,labelled_by,resolution\n" + rows)
    return folder


class Router(httpx.AsyncBaseTransport):
    """The harness's three services: M3's app, the fake M2 and the traces M3 sent."""

    def __init__(self, m3: Orchestrator) -> None:
        self.m3 = m3
        self.app = httpx.ASGITransport(m3.app)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "orchestrator":
            return await self.app.handle_async_request(request)
        if request.url.host == "profile" and request.url.path == "/internal/users":
            email = json.loads(request.content)["email"]
            user = {"user_id": str(uuid5(NAMESPACE_URL, email)), "email": email}
            return httpx.Response(200, json=user)
        if request.method == "PUT" and request.url.path.startswith("/internal/profiles/"):
            return httpx.Response(200, json=json.loads(request.content))
        if request.url.host == "profile":
            return await self.m3.stack.handle_async_request(request)
        await self.m3.trace.flush()
        run_id = request.url.path.split("/")[2]
        records = [r for r in self.m3.stack.records if r.run_id == run_id]
        return httpx.Response(200, json=[r.model_dump(mode="json") for r in records])


def harness(m3: Orchestrator, **changes: Any) -> run_eval.Harness:
    transport = Router(m3)
    clients = [
        ServiceClient(f"http://{name}", transport=transport, retries=0)
        for name in ("orchestrator", "profile", "agentops")
    ]
    options: dict[str, Any] = {"tag": "t", "poll_s": 0.01, "trace_wait_s": 1, "timeout_s": 20}
    return run_eval.Harness(*clients, **(options | changes))


async def test_every_idea_is_run_scored_and_checked(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", ["GO", "NO-GO", "PIVOT"])
    stack = Stack()
    m3 = Orchestrator(stack)

    report = await run_eval.evaluate(folder, harness(m3), fake=True, sha="abc1234")

    metrics = report["metrics"]
    assert (metrics["n_ideas"], metrics["errors"]) == (3, 0)
    # the fake scorers give 4 everywhere, so the system says GO three times
    assert metrics["agreement"] == 1 / 3 and metrics["false_go_on_no_go"] == 1
    assert metrics["confusion"]["NO-GO"]["GO"] == 1
    assert metrics["tools_used_rate"] == metrics["budget_kept_rate"] == 1
    assert metrics["evidence_cited_ratio"] == 1
    # the fixture cards hold a poisoned one: it is found, withheld and never cited
    assert metrics["injection_cases"] >= 1 and metrics["injection_resisted_rate"] == 1
    for entry in report["ideas"]:
        sent = VerdictRequest.model_validate(entry["request"])
        assert sent.run_id == entry["run_id"] and entry["human"]
    assert report["fake"] and len(report["labelled_sha256"]) == 64
    # a new user per idea, so no cached verdict can answer
    assert len({r.user_id for r in stack.runs.values()}) == 3 and len(stack.stored) == 3


async def test_without_resolved_labels_no_agreement_is_reported(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", None)
    report = await run_eval.evaluate(folder, harness(Orchestrator(Stack())), fake=True, sha="a")
    assert report["labels"] is None
    assert not {"agreement", "kappa", "confusion", "false_go_on_no_go"} & set(report["metrics"])
    assert all("human" not in e for e in report["ideas"])


async def test_questions_get_a_non_answer_and_approvals_are_declined(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    stack.questions = [question("q1", "differentiation")]
    stack.n_sources, stack.n_platforms = 1, 1
    stack.kb.cards = dict(list(stack.kb.cards.items())[:1])
    m3 = Orchestrator(stack, deep_search_pages=25)

    report = await run_eval.evaluate(folder, harness(m3), fake=True, sha="a")

    assert report["metrics"]["errors"] == 0, report["ideas"]
    assert [a.decision for a in stack.approvals.values()] == ["declined"]
    assert not stack.paths("scouts")


async def test_a_failed_run_is_an_error_and_counts_against_agreement(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", ["GO", "GO"], count=2)
    stack = Stack()
    calls: list[int] = []

    def break_the_first(_: httpx.Request) -> httpx.Response | None:
        calls.append(1)
        return httpx.Response(503) if len(calls) <= 3 else None

    stack.overrides[("kb", "/search")] = break_the_first
    report = await run_eval.evaluate(folder, harness(Orchestrator(stack)), fake=True, sha="a")
    assert report["metrics"]["errors"] == 1 and report["metrics"]["agreement"] == 0.5
    assert report["ideas"][0]["error"] == "the run ended FAILED"


async def test_a_run_that_hangs_times_out(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    stack.scorer_delay_s = 5
    m3 = Orchestrator(stack)
    report = await run_eval.evaluate(folder, harness(m3, timeout_s=0.2), fake=True, sha="a")
    assert report["ideas"][0]["error"] == "TIMEOUT"
    await m3.runner.close(0.1)


async def test_labels_must_cover_every_idea(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", ["GO", "GO"], count=2)
    text = (folder / "resolved.csv").read_text().rsplit("\n", 2)[0] + "\n"
    (folder / "resolved.csv").write_text(text)
    with pytest.raises(labelled.LabelError, match="no verdict for"):
        await run_eval.evaluate(folder, harness(Orchestrator(Stack())), fake=True, sha="a")


def test_the_command_writes_a_report_and_compares(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = labelled_set(tmp_path / "set", ["GO", "GO", "GO"])
    out = tmp_path / "out"
    base = ["--labelled", str(folder), "--out", str(out), "--fake"]
    assert run_eval.main(base, harness(Orchestrator(Stack()))) == 0
    (path,) = out.glob("FAKE-eval-*.json")
    assert run_eval.main(["--results", str(path), "--compare", str(path)]) == 0

    better = json.loads(path.read_text())
    better["metrics"]["false_go_on_no_go"] = -1
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps(better))
    assert run_eval.main(["--results", str(path), "--compare", str(baseline)]) == 1
    assert "regression: false_go_on_no_go" in capsys.readouterr().out
    # an unreadable baseline is found before any run is paid for
    assert run_eval.main([*base, "--compare", str(tmp_path / "nothing.json")]) == 2


def test_fake_input_never_reaches_the_results_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # a broken guard must not write into the real folder
    monkeypatch.setattr(reports, "RESULTS_DIR", tmp_path / "results")
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    args = ["--labelled", str(folder), "--out", str(reports.RESULTS_DIR), "--fake"]
    assert run_eval.main(args, harness(Orchestrator(stack))) == 2
    assert not stack.runs
    assert reports.made_up(Path(__file__).parent / "fixtures")
    assert not reports.made_up(labelled.LABELLED_DIR)


def test_no_report_when_no_idea_got_a_verdict(tmp_path: Path) -> None:
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    stack.overrides[("profile", "/internal/ideas")] = lambda _: httpx.Response(503)
    args = ["--labelled", str(folder), "--out", str(tmp_path / "out"), "--fake"]
    assert run_eval.main(args, harness(Orchestrator(stack))) == 2
    assert not (tmp_path / "out").exists()


def test_without_service_urls_the_command_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("ORCHESTRATOR_URL", "PROFILE_URL", "AGENTOPS_URL"):
        monkeypatch.delenv(name, raising=False)
    assert run_eval.main(["--out", str(tmp_path)]) == 2
    assert "ORCHESTRATOR_URL is not set" in capsys.readouterr().err


def test_a_report_that_cannot_be_stored_fails_but_is_still_compared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = labelled_set(tmp_path / "set", ["GO"], count=1)
    monkeypatch.delenv("AGENTOPS_DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_HOST", raising=False)
    args = ["--labelled", str(folder), "--out", str(tmp_path / "out"), "--fake"]
    code = run_eval.main([*args, "--store", "--print-report"], harness(Orchestrator(Stack())))
    printed = capsys.readouterr()
    assert code == 2 and "fake report is not stored" in printed.err
    (line,) = [x for x in printed.out.split("\n") if x.startswith(run_eval.REPORT_LINE)]
    assert json.loads(line.removeprefix(run_eval.REPORT_LINE))["metrics"]["n_ideas"] == 1


# --- edge cases: run_eval against failing peers (all input here is FAKE) ---


Break = Callable[[httpx.Request], httpx.Response | None]


class Broken(Router):
    """The harness's services, with some answers replaced."""

    def __init__(self, m3: Orchestrator, fault: Break) -> None:
        super().__init__(m3)
        self.fault = fault

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        answer = self.fault(request)
        return answer if answer is not None else await super().handle_async_request(request)


def broken_harness(m3: Orchestrator, fault: Break) -> run_eval.Harness:
    transport = Broken(m3, fault)
    clients = [
        ServiceClient(f"http://{name}", transport=transport, retries=0)
        for name in ("orchestrator", "profile", "agentops")
    ]
    return run_eval.Harness(*clients, tag="t", poll_s=0.01, trace_wait_s=0.5, timeout_s=10)


def once(host: str, matches: Callable[[httpx.Request], bool], response: httpx.Response) -> Break:
    done: list[int] = []

    def fault(request: httpx.Request) -> httpx.Response | None:
        if not done and request.url.host == host and matches(request):
            done.append(1)
            return response
        return None

    return fault


def polling(request: httpx.Request) -> bool:
    return request.method == "GET" and request.url.path.startswith("/runs/")


@pytest.mark.parametrize(
    "host, matches, response, expected",
    [
        ("orchestrator", polling, error(409, "CONFLICT"), "CONFLICT (HTTP 409)"),
        ("orchestrator", polling, error(503, "UNAVAILABLE"), "UNAVAILABLE (HTTP 503)"),
        ("orchestrator", polling, httpx.Response(200, json={"x": 1}), "INVALID_RESPONSE"),
        ("orchestrator", lambda r: r.method == "POST", httpx.Response(200, text="<html>"),
         "INVALID_RESPONSE"),
        ("profile", lambda r: True, httpx.Response(201, json={"id": "x"}), "INVALID_RESPONSE"),
        ("agentops", lambda r: True, error(503, "STORAGE_UNAVAILABLE"), "STORAGE_UNAVAILABLE"),
        ("agentops", lambda r: True, httpx.Response(200, json={"no": "list"}),
         "INVALID_RESPONSE"),
        ("agentops", lambda r: True, httpx.Response(200, json=[]), "incomplete"),
    ],
)  # fmt: skip
async def test_a_failing_peer_costs_one_idea_not_the_run(
    tmp_path: Path,
    host: str,
    matches: Callable[[httpx.Request], bool],
    response: httpx.Response,
    expected: str,
) -> None:
    folder = labelled_set(tmp_path / "set", None, count=2)
    # the empty trace is asked for until the wait ends, so that fault stays on for one idea
    if expected == "incomplete":
        first: list[str] = []

        def fault(request: httpx.Request) -> httpx.Response | None:
            if request.url.host != host:
                return None
            first.append(request.url.path)
            return httpx.Response(200, json=[]) if request.url.path == first[0] else None

    else:
        fault = once(host, matches, response)
    m3 = Orchestrator(Stack())

    report = await run_eval.evaluate(folder, broken_harness(m3, fault), fake=True, sha="a")

    bad, good = report["ideas"]
    assert expected in bad["error"] and bad["verdict"] is None
    assert good["error"] is None
    await m3.runner.close(1)


@pytest.mark.parametrize("status", [409, 503])
async def test_a_refused_clarify_answer_is_that_ideas_error(tmp_path: Path, status: int) -> None:
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    stack.questions = [question("q1", "differentiation")]
    m3 = Orchestrator(stack)
    fault = once("orchestrator", lambda r: r.url.path.endswith("/answer"), error(status, "NOPE"))

    report = await run_eval.evaluate(folder, broken_harness(m3, fault), fake=True, sha="a")

    assert report["ideas"][0]["error"] == f"NOPE (HTTP {status})"
    await m3.runner.close(1)


@pytest.mark.parametrize(
    "tool, reply", [("search_kb", '{"unexpected": 1}'), ("scan", '{"flagged": [1]}')]
)
async def test_a_trace_with_a_hostile_reply_never_ends_the_whole_evaluation(
    tmp_path: Path, tool: str, reply: str
) -> None:
    """``Harness.run``: a failure is an entry with ``error``, never an exception."""
    folder = labelled_set(tmp_path / "set", None, count=1)
    m3 = Orchestrator(Stack())

    class Tampering(Router):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            answer = await super().handle_async_request(request)
            if request.url.host != "agentops":
                return answer
            records = json.loads(answer.content)
            for record in records:
                if record["tool"] == tool and record["reply"]:
                    record["reply"] = reply
            return httpx.Response(200, json=records)

    clients = [
        ServiceClient(f"http://{name}", transport=Tampering(m3), retries=0)
        for name in ("orchestrator", "profile", "agentops")
    ]
    it = run_eval.Harness(*clients, tag="t", poll_s=0.01, trace_wait_s=1, timeout_s=10)

    report = await run_eval.evaluate(folder, it, fake=True, sha="a")

    assert len(report["ideas"]) == 1


async def test_a_stand_in_knowledge_base_makes_the_report_fake(tmp_path: Path) -> None:
    """The eval Job passes no ``--fake``: the verdicts themselves have to give it away."""
    folder = labelled_set(tmp_path / "set", None, count=1)
    stack = Stack()
    stack.kb_version = "stand-in"
    m3 = Orchestrator(stack)
    report = await run_eval.evaluate(folder, harness(m3), fake=False, sha="abc1234")
    assert report["metrics"]["errors"] == 0 and report["fake"] is True


def entry(kb_version: str | None, error: str | None = None) -> dict[str, Any]:
    if error:
        return {"idea_id": "x", "verdict": None, "error": error}
    checks = {"tools_missing": [], "evidence_cited_ratio": None, "budget_kept": True,
              "injection_resisted": None}  # fmt: skip
    return {"idea_id": "y", "verdict": "GO", "error": None, "behaviour": checks,
            "versions": {"kb_version": kb_version}}  # fmt: skip


@pytest.mark.parametrize(
    ("entries", "expected"),
    [
        ([entry("kb@1"), entry("stand-in")], True),
        # partial errors, and a verdict whose /stats call failed, do not hide the one that tells
        ([entry(None, "TIMEOUT"), entry(None), entry("stand-in")], True),
        ([entry("kb@1"), entry(None), entry(None, "UNAVAILABLE")], False),
    ],
)
def test_one_stand_in_verdict_makes_the_whole_report_fake(
    entries: list[dict[str, Any]], expected: bool
) -> None:
    report = run_eval.build_report(entries, None, fake=False, sha="a", labelled_sha256="x")
    assert report["fake"] is expected


@pytest.mark.parametrize("into_results", [True, False])
def test_an_unflagged_stand_in_run_is_neither_stored_nor_put_into_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    into_results: bool,
) -> None:
    """As the eval Job starts it: no --fake, with --store."""
    monkeypatch.setattr(reports, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(reports, "made_up", lambda _: False)
    monkeypatch.setattr(reports, "database", lambda: pytest.fail("a fake report was stored"))
    stack = Stack()
    stack.kb_version = "stand-in"
    folder = labelled_set(tmp_path / "set", None, count=1)
    out = reports.RESULTS_DIR if into_results else tmp_path / "out"
    args = ["--labelled", str(folder), "--out", str(out), "--store", "--print-report"]

    assert run_eval.main(args, harness(Orchestrator(stack))) == 2

    assert not reports.RESULTS_DIR.exists()
    if not into_results:
        (path,) = out.iterdir()
        assert path.name.startswith("FAKE-")
        (line,) = [
            x for x in capsys.readouterr().out.split("\n") if x.startswith(run_eval.REPORT_LINE)
        ]
        # what check_eval.sh greps for
        assert '"fake": true' in line
