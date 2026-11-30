"""Explicit, scoped live demonstrations for the dedicated Calico test cluster."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, cast

from ci.delivery.cluster import CONTEXT, NAMESPACE, guard, kube, run, save
from ci.delivery.release import ROOT
from ci.delivery.smoke import smoke, validate_origin

LOAD = """
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from urllib.request import urlopen

end = monotonic() + 150
def send():
    count = 0
    while monotonic() < end and count < 50000:
        with urlopen("http://gateway:8000/health", timeout=2) as response:
            if response.status != 200:
                raise RuntimeError("unhealthy gateway during load")
        count += 1
    return count

with ThreadPoolExecutor(max_workers=8) as pool:
    print("successful health requests:", sum(pool.map(lambda _: send(), range(8))))
"""


def policy() -> str:
    external = run([str(ROOT / "scripts/netpol_test.sh")], timeout=100)
    frontend = kube(
        "exec",
        "deployment/ui",
        "--",
        "sh",
        "-ec",
        """
        nslookup profile.idea-validator.svc.cluster.local >/dev/null
        wget -q -T 5 -O /dev/null http://gateway:8000/health
        if output="$(wget -T 5 -O /dev/null http://profile:8000/ready 2>&1)"; then
            echo 'Frontend unexpectedly reached Profile' >&2
            exit 1
        fi
        case "$output" in
            *timed*out*|*timeout*|*Connection*refused*|*Connection*reset*) ;;
            *) echo 'Could not prove a frontend connection denial' >&2; exit 1 ;;
        esac
        echo 'Frontend DNS and Gateway succeeded; Profile TCP connection denied'
        """,
    )
    backend = kube(
        "exec",
        "deployment/orchestrator",
        "--",
        "python",
        "-c",
        "from urllib.request import urlopen; "
        "r=urlopen('http://profile:8000/ready', timeout=5); "
        "assert r.status == 200; print('Orchestrator to Profile readiness HTTP 200')",
    )
    return external + frontend + backend


def deployment() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(kube("get", "deployment/gateway", "-o", "json")))


def image_of(workload: dict) -> str:
    return next(
        str(container["image"])
        for container in workload["spec"]["template"]["spec"]["containers"]
        if container["name"] == "gateway"
    )


def rollback(origin: str) -> str:
    validate_origin(origin)
    before = deployment()
    revision = before["metadata"]["annotations"]["deployment.kubernetes.io/revision"]
    original = image_of(before)
    prefix, _, _ = original.rpartition(":")
    if not prefix.startswith("ghcr.io/") or not revision.isdigit():
        raise ValueError("Expected a published Gateway and a numeric Deployment revision")
    bad = f"{prefix}:a10-missing-rollback-test"
    readiness = []
    try:
        kube("set", "image", "deployment/gateway", f"gateway={bad}")
        try:
            kube("rollout", "status", "deployment/gateway", "--timeout=45s", timeout=55)
        except (subprocess.SubprocessError, OSError):
            pods = json.loads(kube("get", "pods", "-l", "app=gateway", "-o", "json"))
            waiting = {
                item.get("state", {}).get("waiting", {}).get("reason")
                for pod in pods["items"]
                for item in pod.get("status", {}).get("containerStatuses", [])
                if item.get("image") == bad
            }
            if not waiting.intersection({"ErrImagePull", "ImagePullBackOff"}):
                raise ValueError(
                    "Bad rollout did not show the expected image-pull failure"
                ) from None
        else:
            raise ValueError("The deliberately missing Gateway image unexpectedly became available")
    finally:
        kube("rollout", "undo", "deployment/gateway", f"--to-revision={revision}")
        readiness.append(
            kube("rollout", "status", "deployment/gateway", "--timeout=120s", timeout=130)
        )
        if image_of(deployment()) != original:
            raise ValueError("Gateway image was not restored")
        readiness.extend(smoke(origin))
    return (
        f"Observed image-pull failure and restored {original} at revision {revision}\n"
        + "\n".join(readiness)
    )


def hpa() -> str:
    start = deployment()["status"].get("replicas", 0)
    if start != 1:
        raise ValueError("Run the HPA test from one idle Gateway replica")
    command = [
        "kubectl",
        "--context",
        CONTEXT,
        "--namespace",
        NAMESPACE,
        "exec",
        "deployment/orchestrator",
        "--",
        "python",
        "-c",
        LOAD,
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as load:
        try:
            due = time.monotonic() + 150
            while time.monotonic() < due:
                if load.poll() is not None:
                    raise ValueError("Gateway load ended before HPA scaling was observed")
                status = json.loads(kube("get", "hpa/gateway", "-o", "json"))["status"]
                replicas = deployment()["status"].get("readyReplicas", 0)
                metrics = [
                    metric
                    for metric in status.get("currentMetrics", [])
                    if metric.get("resource", {}).get("name") == "cpu"
                    and isinstance(metric["resource"]["current"].get("averageUtilization"), int)
                ]
                if metrics and status.get("desiredReplicas", 0) > start and replicas > start:
                    return (
                        json.dumps(
                            {
                                "initial": start,
                                "desired": status["desiredReplicas"],
                                "ready": replicas,
                                "metrics": metrics,
                            },
                            indent=2,
                        )
                        + "\n"
                    )
                time.sleep(5)
            raise ValueError("Gateway HPA did not add a ready replica during bounded load")
        finally:
            if load.poll() is None:
                load.terminate()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("check", choices=("policy", "rollback", "metrics", "hpa"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    guard()
    if args.check == "policy":
        evidence = policy()
    elif args.check == "rollback":
        evidence = rollback(os.environ["A10_SMOKE_URL"])
    elif args.check == "hpa":
        evidence = hpa()
    else:
        evidence = kube("top", "pods", "--containers")
    evidence += "\n"
    save(args.output, evidence)
    print(evidence, end="")


if __name__ == "__main__":
    main()
