"""A4's migration, seed, and collection workloads share the platform wiring."""

from pathlib import Path

import yaml


def documents(path: str) -> list[dict]:
    return list(yaml.safe_load_all(Path(path).read_text()))


def env(container: dict) -> dict:
    return {entry["name"]: entry for entry in container["env"]}


def test_kb_migration_and_seed_share_image_and_database() -> None:
    deployment = documents("k8s/base/kb.yaml")[0]["spec"]["template"]
    migration = deployment["spec"]["initContainers"][0]
    api = deployment["spec"]["containers"][0]
    seed_job = documents("k8s/overlays/dev/seed/seed-job.yaml")[0]["spec"]["template"]
    seed = seed_job["spec"]["containers"][0]
    assert migration["image"] == api["image"] == seed["image"]
    assert env(migration) == env(api) == env(seed)
    assert env(seed)["POSTGRES_PASSWORD"]["valueFrom"] == {
        "secretKeyRef": {"name": "db", "key": "POSTGRES_PASSWORD"}
    }
    assert [deployment["metadata"]["labels"]["tier"], seed_job["metadata"]["labels"]["tier"]] == [
        "backend",
        "backend",
    ]
    assert migration["command"] == ["python", "-m", "kb.migrate"]
    assert seed["command"][:4] == ["python", "-m", "kb.snapshot", "seed"]
    artifact = seed["command"][4]
    dockerfile = Path("services/kb/Dockerfile").read_text()
    assert f"COPY data/snapshots/{Path(artifact).name} {artifact}" in dockerfile
    assert f"COPY data/snapshots/{Path(artifact).name}.sha256 {artifact}.sha256" in dockerfile
    assert "kb-image" in documents("k8s/overlays/dev/kustomization.yaml")[0]["components"]
    assert "../kb-image" in documents("k8s/overlays/dev/seed/kustomization.yaml")[0]["components"]


def test_scout_and_scheduled_publish_use_internal_kb() -> None:
    deploy = documents("k8s/base/scouts.yaml")[0]["spec"]["template"]
    scheduled = [
        document["spec"]["jobTemplate"]["spec"]["template"]
        for document in documents("k8s/base/scout-cronjobs.yaml")
    ]
    app_config = documents("k8s/base/kustomization.yaml")[0]["configMapGenerator"][0]
    assert "KB_URL=http://kb:8000" in app_config["literals"]
    for pod in [deploy, *scheduled]:
        scout = pod["spec"]["containers"][0]
        assert pod["metadata"]["labels"]["tier"] == "backend"
        assert env(scout)["SCOUTS_PUBLISH_ENABLED"]["value"] == "true"
        assert {"configMapRef": {"name": "app-config"}} in scout["envFrom"]
    for pod in scheduled:
        timeout = env(pod["spec"]["containers"][0])["SCOUTS_PUBLISH_TIMEOUT_S"]
        assert timeout["value"] == "1800"
