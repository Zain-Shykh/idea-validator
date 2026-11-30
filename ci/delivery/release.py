"""Render, deploy, smoke and restore a dedicated idea-validator release."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

import yaml

from ci.delivery.cluster import FIELD_MANAGER, NAMESPACE, guard, kube, manifest, run, save
from ci.delivery.smoke import smoke, validate_origin

ROOT = Path(__file__).resolve().parents[2]
SOURCE = re.compile(r"(?:^|/)idea-validator-([a-z0-9-]+):")
OWNER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REVISION = re.compile(r"[a-f0-9]{40}")
PERSISTENT = {"Namespace", "PersistentVolumeClaim", "Job"}


def render(revision: str, owner: str) -> str:
    if not REVISION.fullmatch(revision) or not OWNER.fullmatch(owner):
        raise ValueError("Expected a full git SHA and a valid GHCR owner")
    images = json.loads(run(["python3", str(ROOT / "scripts/image_matrix.py")]))["include"]
    # Kustomize resolves local A7/A8/A9 image names as well as upstream GHCR names.
    transforms = []
    for entry in images:
        name = f"idea-validator-{entry['name']}"
        target = f"ghcr.io/{owner}/{name}"
        for existing in (name, f"ghcr.io/zain-shykh/{name}"):
            transforms.append({"name": existing, "newName": target, "newTag": revision[:7]})

    with TemporaryDirectory(prefix=".a10-render-", dir=ROOT / "k8s/overlays") as directory:
        path = Path(directory)
        save(
            path / "kustomization.yaml",
            json.dumps(
                {
                    "apiVersion": "kustomize.config.k8s.io/v1beta1",
                    "kind": "Kustomization",
                    "resources": ["../a10"],
                    "images": transforms,
                }
            ),
        )
        result = run(["kubectl", "kustomize", directory])

    source_names = {item["name"] for item in images}
    items = list(yaml.safe_load_all(result))
    validate_release(items)
    for item in items:
        kind, spec = item["kind"], item.get("spec", {})
        if kind == "CronJob":
            spec = spec["jobTemplate"]["spec"]
        elif kind not in {"Deployment", "Job"}:
            continue
        pod = spec["template"]["spec"]
        for container in pod["containers"] + pod.get("initContainers", []):
            image = container["image"]
            match = SOURCE.search(image)
            if match and match[1] in source_names:
                expected = f"ghcr.io/{owner}/idea-validator-{match[1]}:{revision[:7]}"
                if image != expected:
                    raise ValueError(f"Release image did not resolve to {expected}")
    return result


def identity(item: dict[str, Any]) -> tuple[str, str]:
    return item["kind"], item["metadata"]["name"]


def resource(item: dict[str, Any]) -> str:
    kind, name = identity(item)
    return f"{kind.lower()}/{name}"


def previous_definition(item: dict[str, Any]) -> dict[str, Any]:
    metadata = item["metadata"]
    annotations = metadata.get("annotations", {})
    if applied := annotations.get("kubectl.kubernetes.io/last-applied-configuration"):
        return cast(dict[str, Any], json.loads(applied))
    return {
        **{key: value for key, value in item.items() if key not in {"status", "metadata"}},
        "metadata": {
            key: metadata[key] for key in ("name", "namespace", "labels") if key in metadata
        },
    }


def validate_release(items: list[dict[str, Any]]) -> None:
    kinds = {
        "Namespace",
        "ConfigMap",
        "Service",
        "PersistentVolumeClaim",
        "Deployment",
        "Ingress",
        "NetworkPolicy",
        "HorizontalPodAutoscaler",
        "CronJob",
        "Job",
    }
    unique = {identity(item) for item in items}
    if len(unique) != len(items) or ("Deployment", "gateway") not in unique:
        raise ValueError("Expected a unique release inventory containing the gateway")
    for item in items:
        kind, name = identity(item)
        ns = item["metadata"].get("namespace")
        if kind not in kinds or (name != NAMESPACE if kind == "Namespace" else ns != NAMESPACE):
            raise ValueError(f"Out-of-scope release resource {kind}/{name}")


def apply(items: list[dict[str, Any]], *, dry_run: bool = False) -> str:
    flags = ["--dry-run=server"] if dry_run else []
    return kube(
        "apply", f"--field-manager={FIELD_MANAGER}", *flags, "-f", "-", data=manifest(items)
    )


def watch(items: list[dict[str, Any]]) -> None:
    names = [resource(item) for item in items if item["kind"] == "Deployment"]
    if names:
        print(kube("rollout", "status", *names, "--timeout=480s", timeout=510), end="")


def snapshot(desired: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    response = kube("get", "--ignore-not-found", "-o", "json", "-f", "-", data=manifest(desired))
    document = json.loads(response) if response.strip() else {"items": []}
    items = document.get("items", [document])
    return {identity(item): item for item in items}


def restore(
    desired: list[dict[str, Any]], before: dict[tuple[str, str], dict[str, Any]]
) -> list[str]:
    errors = []
    reverted = []
    for item in reversed(desired):
        kind, name = identity(item)
        if kind in PERSISTENT:
            continue
        try:
            old = before.get((kind, name))
            if old is None:
                # Only resources created by this failed attempt are eligible for removal.
                kube("delete", resource(item), "--ignore-not-found", "--wait=false")
                continue
            if kind == "Deployment":
                revision = (
                    old["metadata"].get("annotations", {}).get("deployment.kubernetes.io/revision")
                )
                if revision and revision.isdigit():
                    try:
                        kube("rollout", "undo", resource(item), f"--to-revision={revision}")
                    except (subprocess.SubprocessError, OSError):
                        # The saved definition also restores fields outside the pod template.
                        print(f"Rollout undo unavailable for {resource(item)}; restoring manifest")
            apply([previous_definition(old)])
            reverted.append(item)
        except (subprocess.SubprocessError, OSError, ValueError):
            errors.append(resource(item))
    try:
        watch(reverted)
    except (subprocess.SubprocessError, OSError):
        errors.append("rollback deployment readiness")
    return errors


def deploy(path: Path, revision: str, origin: str) -> None:
    if not REVISION.fullmatch(revision):
        raise ValueError("Expected a full git SHA")
    payload = path.read_text(encoding="utf-8")
    if payload != render(revision, os.getenv("GHCR_OWNER", "zain-shykh")):
        raise ValueError("Release manifest does not match the checked-out revision")
    desired = list(yaml.safe_load_all(payload))
    validate_release(desired)
    validate_origin(origin)
    guard()
    if (
        kube("get", "secret/a10-ingress-tls", "-o", "jsonpath={.type}").strip()
        != "kubernetes.io/tls"
    ):
        raise ValueError("The dedicated Ingress needs the a10-ingress-tls TLS Secret")
    config = next(
        item["metadata"]["name"]
        for item in desired
        if item["kind"] == "ConfigMap" and item["metadata"]["name"].startswith("app-config-")
    )
    marker = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": "a10-delivered-release", "namespace": NAMESPACE},
        "data": {"revision": revision, "app-config": config},
    }
    inventory = [*desired, marker]
    # Preflight and snapshots are read-only. Data volumes are retained on recovery.
    apply(inventory, dry_run=True)
    before = snapshot(inventory)
    try:
        print(apply(desired), end="")
        jobs = [resource(item) for item in desired if item["kind"] == "Job"]
        if jobs:
            print(
                kube("wait", "--for=condition=complete", *jobs, "--timeout=240s", timeout=260),
                end="",
            )
        watch(desired)
        for line in smoke(origin):
            print(line)
        apply([marker])
    except (Exception, KeyboardInterrupt):
        print("Delivery failed; restoring previously observed workload definitions")
        errors = restore(desired, before)
        if not errors:
            errors = restore([marker], before)
        if errors:
            try:
                kube("delete", "configmap/a10-delivered-release", "--ignore-not-found")
            except (subprocess.SubprocessError, OSError):
                errors.append("invalidate accepted release marker")
            print(f"Rollback needs attention for: {', '.join(errors)}")
        else:
            print("Previous workload definitions restored; persistent data retained")
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("render", "deploy"))
    parser.add_argument("--revision", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.operation == "render":
        save(args.manifest, render(args.revision, os.getenv("GHCR_OWNER", "zain-shykh")))
    else:
        deploy(args.manifest, args.revision, os.environ["A10_SMOKE_URL"])


if __name__ == "__main__":
    main()
