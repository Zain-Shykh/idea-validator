"""The scheduled collector uses the Scout image and internal backend network."""

from pathlib import Path

import pytest
import yaml

BASE = Path("k8s/base")
CRONS = list(yaml.safe_load_all((BASE / "scout-cronjobs.yaml").read_text()))
SCOUTS = list(yaml.safe_load_all((BASE / "scouts.yaml").read_text()))
BASE_CONFIG = yaml.safe_load((BASE / "kustomization.yaml").read_text())


@pytest.mark.parametrize(
    ("name", "schedule", "source", "pages"),
    [
        ("scout-hn", "0 */6 * * *", "hn", "6"),
        ("scout-github", "20 2 * * *", "github", "6"),
        ("scout-yc", "40 3 * * 1", "yc", "4"),
    ],
)
def test_scheduled_scouts_share_image_without_joining_service(
    name: str, schedule: str, source: str, pages: str
) -> None:
    assert "scout-cronjobs.yaml" in BASE_CONFIG["resources"]
    cron = next(document for document in CRONS if document["metadata"]["name"] == name)
    spec = cron["spec"]
    assert (spec["schedule"], spec["timeZone"], spec["concurrencyPolicy"]) == (
        schedule,
        "Etc/UTC",
        "Forbid",
    )
    job = spec["jobTemplate"]["spec"]
    assert job["activeDeadlineSeconds"] < 120
    deployment = next(resource for resource in SCOUTS if resource["kind"] == "Deployment")
    service = next(resource for resource in SCOUTS if resource["kind"] == "Service")
    labels = job["template"]["metadata"]["labels"]
    assert labels["tier"] == "backend" and labels["app"] != "tools"
    assert any(labels.get(key) != value for key, value in service["spec"]["selector"].items())
    container = job["template"]["spec"]["containers"][0]
    assert container["image"] == deployment["spec"]["template"]["spec"]["containers"][0]["image"]
    assert container["command"] == ["python", "-m", "scouts"]
    assert container["args"] == ["--source", source, "--pages", pages]
    assert {"configMapRef": {"name": "app-config"}} in container["envFrom"]
