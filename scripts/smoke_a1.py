"""Drive A1's built UI origin and check the schema and run-correlated downstream hops."""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator

from common.contracts.core import RunState, RunStatus, Verdict, VerdictLabel
from common.contracts.gateway import RunAccepted

ROOT = Path(__file__).resolve().parents[1]


def exercise(origin: str) -> dict[str, object]:
    with (
        httpx.Client(base_url=origin, timeout=10, trust_env=False) as ui,
        httpx.Client(base_url=origin, timeout=10, trust_env=False) as stranger,
    ):
        html = ui.get("/").raise_for_status().text
        asset = re.search(r'src="(/assets/[^"]+\.js)"', html)
        assert '/config.js"' in html and asset, "expected the built UI HTML"
        ui.get(asset[1]).raise_for_status()
        assert ui.get("/ready").raise_for_status().json() == {"status": "ready"}
        config = ui.get("/config.js").raise_for_status()
        match = re.fullmatch(
            r'window\.ideaValidator = \{"apiBase":"(/api)"(?:,"demoMode":true)?\};\s*',
            config.text,
        )
        assert match, "expected runtime configuration for the same-origin /api prefix"
        api = match[1]
        assert ui.get(f"{api}/health").raise_for_status().json() == {"status": "ok"}
        assert ui.get(f"{api}/ready").raise_for_status().json() == {"status": "ready"}
        reply = ui.post(
            f"{api}/validate",
            json={"idea": {"title": "Campus room finder", "text": "Find unused study rooms."}},
            headers={"X-User-Id": "forged-browser-header"},
        )
        reply.raise_for_status()
        assert reply.status_code == 202
        accepted = RunAccepted.model_validate_json(reply.content)
        path = f"{api}/runs/{accepted.run_id}"
        assert stranger.get(path, headers={"X-User-Id": "forged-browser-header"}).status_code == 404
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            status_reply = ui.get(path).raise_for_status()
            assert status_reply.status_code == 200
            state = RunStatus.model_validate_json(status_reply.content)
            if state.status is RunState.COMPLETED:
                assert state.result is not None and len(state.result.verdicts) == 1
                break
            if state.status is RunState.AWAITING_APPROVAL:
                approval = state.pending.approval if state.pending else None
                assert approval is not None
                ui.post(
                    f"{path}/approve",
                    json={"approval_id": approval.approval_id, "decision": "decline"},
                ).raise_for_status()
            else:
                assert state.status in {RunState.QUEUED, RunState.RUNNING}, state.status
            time.sleep(0.4)
        else:
            raise TimeoutError("A1 run did not complete within 90 seconds")

        card = state.result.verdicts[0]
        assert (card.run_id, card.idea_id, card.version) == (
            accepted.run_id,
            accepted.idea_id,
            accepted.version,
        )
        assert card.verdict is VerdictLabel.INSUFFICIENT_EVIDENCE and card.missing
        schema = json.loads((ROOT / "libs/common/schemas/core.Verdict.json").read_text())
        wire = status_reply.json()["result"]["verdicts"][0]
        Draft202012Validator(schema).validate(wire)
        Verdict.model_validate_json(json.dumps(wire))
        return {
            "ui_asset": asset[1],
            "api_prefix": api,
            "accepted_http": reply.status_code,
            "foreign_run_http": 404,
            "status_http": 200,
            "run_id": accepted.run_id,
            "idea_id": accepted.idea_id,
            "status": state.status,
            "verdict": card.verdict,
            "dimensions": len(card.scores),
            "exported_schema": "core.Verdict.json",
        }


def prove_hops(run_id: str) -> list[str]:
    tools = set()
    expected = {"search_kb", "input_rail", "final_verdict"}
    verdict_http = False
    orchestrator_http = False
    for line in sys.stdin:
        verdict_http |= bool(re.search(r'"POST /verdict HTTP/[^"]+" 200', line))
        orchestrator_http |= bool(re.search(r'"POST /runs HTTP/[^"]+" 202', line))
        if not line.lstrip().startswith("{"):
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if (
            record.get("run_id") == run_id
            and record.get("kind") == "tool_call"
            and record.get("tool") in expected
            and not record.get("error")
            and not record.get("cache_hit")
        ):
            tools.add(record["tool"])
    assert orchestrator_http, "missing successful orchestrator POST /runs access log"
    assert verdict_http, "missing successful verdict POST /verdict access log"
    assert expected <= tools, f"missing successful run traces: {sorted(expected - tools)}"
    return sorted(tools)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="mode", required=True)
    http = command.add_parser("http")
    http.add_argument("origin")
    trace = command.add_parser("trace")
    trace.add_argument("run_id")
    args = parser.parse_args()
    if args.mode == "http":
        print(json.dumps(exercise(args.origin)))
    else:
        print(json.dumps({"run_id": args.run_id, "successful_downstream_tools": prove_hops(
            args.run_id
        ), "orchestrator_POST_runs": 202, "verdict_POST_verdict": 200}))  # fmt: skip


if __name__ == "__main__":
    main()
