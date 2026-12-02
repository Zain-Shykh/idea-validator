"""Run the released Z10 evaluator against the accepted test deployment."""

import argparse
import json
import math
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import yaml

from ci.delivery.cluster import NAMESPACE, guard, kube, manifest, save
from ci.delivery.release import OWNER, REVISION, ROOT


def prerequisites(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    job_path = root / "k8s/base/eval-job.yaml"
    baseline_path = root / "eval/results/baseline.json"
    inputs = [
        job_path,
        root / "jobs/evaluation/Dockerfile",
        root / "eval/labelled/resolved.csv",
        baseline_path,
    ]
    absent = [str(path.relative_to(root)) for path in inputs if not path.is_file()]
    if absent:
        raise ValueError(f"Nightly evaluation prerequisites missing: {', '.join(absent)}")
    baseline = json.loads(baseline_path.read_text())
    metrics = baseline.get("metrics", {})
    if (
        baseline.get("kind") != "eval"
        or baseline.get("fake") is not False
        or not baseline.get("labelled_sha256")
        or not all(
            isinstance(metrics.get(key), (int, float))
            and not isinstance(metrics[key], bool)
            and math.isfinite(metrics[key])
            for key in ("agreement", "false_go_on_no_go")
        )
    ):
        raise ValueError("Nightly evaluation requires an approved real labelled baseline")
    return yaml.safe_load(job_path.read_text()), baseline


def prepare(
    job: dict, baseline: dict, revision: str, attempt: str, owner: str, config: str
) -> tuple[dict, dict]:
    if (
        not REVISION.fullmatch(revision)
        or not OWNER.fullmatch(owner)
        or not re.fullmatch(r"[0-9]{1,12}", attempt)
    ):
        raise ValueError("Invalid evaluation revision, build number or image owner")
    if not re.fullmatch(r"app-config-[a-z0-9]+", config):
        raise ValueError("The accepted release has no valid app ConfigMap")
    name = f"a10-eval-{revision[:7]}-{attempt}"
    job["metadata"] = {**job["metadata"], "name": name, "namespace": NAMESPACE}
    job["spec"]["ttlSecondsAfterFinished"] = 86400
    pod = job["spec"]["template"]["spec"]
    (container,) = pod["containers"]
    container["image"] = f"ghcr.io/{owner}/idea-validator-evaluation:{revision[:7]}"
    for source in container["envFrom"]:
        if source.get("configMapRef", {}).get("name") == "app-config":
            source["configMapRef"]["name"] = config
            break
    else:
        raise ValueError("Z10 Job has no application configuration reference")
    volume = next(item for item in pod["volumes"] if item["name"] == "baseline")
    volume["configMap"]["name"] = name
    baseline_map = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": name, "namespace": NAMESPACE},
        "data": {"baseline.json": json.dumps(baseline)},
    }
    return job, baseline_map


def wait(job: str, deadline: int) -> str:
    end = time.monotonic() + deadline
    while time.monotonic() < end:
        data = json.loads(kube("get", f"job/{job}", "-o", "json"))
        for condition in data.get("status", {}).get("conditions", []):
            if condition["status"] == "True" and condition["type"] in {"Complete", "Failed"}:
                return str(condition["type"])
        time.sleep(10)
    raise TimeoutError("Evaluation Job did not finish; inspect the retained Job")


def run_nightly(revision: str, attempt: str, report_path: Path, deadline: int) -> int:
    job, baseline = prerequisites(ROOT)
    guard()
    marker = json.loads(kube("get", "configmap/a10-delivered-release", "-o", "json"))["data"]
    if marker["revision"] != revision:
        raise ValueError("Nightly checkout is not the accepted test-cluster release")
    job, baseline_map = prepare(
        job,
        baseline,
        revision,
        attempt,
        os.getenv("GHCR_OWNER", "zain-shykh"),
        marker["app-config"],
    )
    name = job["metadata"]["name"]
    kube("create", "--dry-run=server", "-f", "-", data=manifest([baseline_map, job]))
    kube("create", "-f", "-", data=manifest([baseline_map]))
    state = ""
    try:
        kube("create", "-f", "-", data=manifest([job]))
        state = wait(name, deadline)
        logs = kube("logs", f"job/{name}", "--container=eval")
        report_line = next(
            (line[12:] for line in reversed(logs.splitlines()) if line.startswith("REPORT_JSON ")),
            None,
        )
        if report_line is None:
            raise ValueError("Evaluation Job did not emit a report")
        report = json.loads(report_line)
        if report.get("kind") != "eval" or report.get("fake") is not False:
            raise ValueError("Evaluation output is not a real evaluation report")
        save(report_path, json.dumps(report, indent=2) + "\n")
        if state == "Complete":
            print("Nightly evaluation passed the Z10 baseline gate")
            return 0
        pods = json.loads(kube("get", "pods", "-l", f"job-name={name}", "-o", "json"))
        codes = [
            container.get("state", {}).get("terminated", {}).get("exitCode")
            for pod in pods["items"]
            for container in pod.get("status", {}).get("containerStatuses", [])
            if container["name"] == "eval"
        ]
        if codes == [1]:
            print("Nightly evaluation regressed against the Z10 baseline")
            return 1
        raise ValueError("Evaluation Job failed outside the metric gate")
    finally:
        if state in {"Complete", "Failed"}:
            kube("delete", f"configmap/{name}", "--ignore-not-found")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    parser.add_argument("--build-number", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=14460)
    args = parser.parse_args()
    try:
        return run_nightly(args.revision, args.build_number, args.report, args.timeout_seconds)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        print(f"Nightly evaluation unavailable: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
