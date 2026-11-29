"""Keep the A0 platform selectors and A1 container ports aligned."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
PORTS = {
    "ui": (5173, 8080),
    "gateway": (8001, 8000),
    "profile": (8002, 8000),
    "scouts": (8004, 8000),
    "tools": (8005, 8000),
    "kb": (8006, 8000),
    "analyst": (8007, 8000),
}


@pytest.mark.parametrize("name", PORTS)
def test_a1_compose_kubernetes_and_image_agree(name: str) -> None:
    external, port = PORTS[name]
    root = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    assert f"services/{name}/compose.yaml" in root["include"]
    compose = yaml.safe_load((ROOT / f"services/{name}/compose.yaml").read_text())["services"][name]
    assert compose["ports"] == [f"127.0.0.1:{external}:{port}"]
    assert compose["build"] == {"context": "../..", "dockerfile": f"services/{name}/Dockerfile"}
    assert compose["image"].startswith(f"idea-validator-{name}:")
    dockerfile = (ROOT / f"services/{name}/Dockerfile").read_text()
    assert re.search(r"^USER \d+(:\d+)?$", dockerfile, re.M)
    assert len(re.findall(r"^FROM .*@sha256:[0-9a-f]{64}", dockerfile, re.M)) == 2
    assert f"http://127.0.0.1:{port}/ready" in dockerfile

    base = yaml.safe_load((ROOT / "k8s/base/kustomization.yaml").read_text())
    assert f"{name}.yaml" in base["resources"]
    deployment, service = yaml.safe_load_all((ROOT / f"k8s/base/{name}.yaml").read_text())
    pod = deployment["spec"]["template"]
    expected_labels = {"app": name, "tier": "frontend" if name == "ui" else "backend"}
    assert expected_labels.items() <= pod["metadata"]["labels"].items()
    assert deployment["spec"]["selector"]["matchLabels"] == service["spec"]["selector"]
    assert service["spec"]["selector"].items() <= pod["metadata"]["labels"].items()
    assert service["spec"]["ports"] == [{"port": port, "targetPort": port}]
    assert pod["spec"]["securityContext"]["runAsNonRoot"]
    (container,) = pod["spec"]["containers"]
    assert container["image"].startswith(f"ghcr.io/zain-shykh/idea-validator-{name}:")
    assert container["ports"] == [{"containerPort": port}]
    assert container["readinessProbe"]["httpGet"] == {"path": "/ready", "port": port}
    assert container["livenessProbe"]["httpGet"] == {"path": "/health", "port": port}

    dev = yaml.safe_load((ROOT / "k8s/overlays/dev/kustomization.yaml").read_text())
    assert "a1" in dev["components"]
    images = [
        image
        for component in ("a1", "kb-image")
        for image in yaml.safe_load(
            (ROOT / f"k8s/overlays/dev/{component}/kustomization.yaml").read_text()
        )["images"]
    ]
    pin = next(image for image in images if image["name"] == container["image"].split(":")[0])
    assert re.fullmatch(r"[0-9a-f]{7,40}", pin["newTag"])
