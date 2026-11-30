"""Command and safety boundary shared by the delivery entry points."""

import json
import subprocess
from pathlib import Path
from typing import Any

CONTEXT = NAMESPACE = "idea-validator"
PROJECT_LABEL = "app.kubernetes.io/part-of"
FIELD_MANAGER = "idea-validator-delivery"


def run(args: list[str], *, data: str | None = None, timeout: int = 60) -> str:
    return subprocess.run(
        args, input=data, check=True, text=True, stdout=subprocess.PIPE, timeout=timeout
    ).stdout


def kube(*args: str, data: str | None = None, timeout: int = 60) -> str:
    return run(
        ["kubectl", "--context", CONTEXT, "--namespace", NAMESPACE, *args],
        data=data,
        timeout=timeout,
    )


def guard() -> None:
    if run(["kubectl", "config", "current-context"]).strip() != CONTEXT:
        raise ValueError(f"Select the dedicated {CONTEXT} context")
    namespace = json.loads(kube("get", "namespace", NAMESPACE, "-o", "json"))
    if namespace.get("metadata", {}).get("labels", {}).get(PROJECT_LABEL) != NAMESPACE:
        raise ValueError("Refusing to use a namespace without the project ownership label")


def manifest(items: list[dict[str, Any]]) -> str:
    return json.dumps({"apiVersion": "v1", "kind": "List", "items": items})


def save(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
