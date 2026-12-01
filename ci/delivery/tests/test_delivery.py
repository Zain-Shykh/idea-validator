import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

import yaml

from ci.delivery import cluster, nightly, release, smoke

SHA = "a" * 40
ORIGIN = "https://idea-validator.local"


def item(kind: str, name: str) -> dict:
    return {
        "apiVersion": "apps/v1" if kind == "Deployment" else "v1",
        "kind": kind,
        "metadata": {"name": name, "namespace": "idea-validator"},
    }


class ReleaseTest(unittest.TestCase):
    def test_scope_excludes_secrets_and_other_namespaces(self) -> None:
        gateway = item("Deployment", "gateway")
        release.validate_release([gateway])
        for invalid in (item("Secret", "db"), {**gateway, "metadata": {"name": "foreign"}}):
            with self.assertRaises(ValueError):
                release.validate_release([gateway, invalid])

    def test_wrong_context_can_make_no_cluster_request(self) -> None:
        with (
            patch.object(cluster, "run", return_value="work"),
            patch.object(cluster, "kube") as api,
        ):
            with self.assertRaisesRegex(ValueError, "dedicated"):
                cluster.guard()
            api.assert_not_called()

    def test_missing_namespace_label_stops(self) -> None:
        with (
            patch.object(cluster, "run", return_value="idea-validator\n"),
            patch.object(cluster, "kube", return_value='{"metadata":{"labels":{}}}') as api,
        ):
            with self.assertRaisesRegex(ValueError, "ownership"):
                cluster.guard()
            api.assert_called_once()

    def test_release_is_accepted_only_after_smoke_and_rollout(self) -> None:
        stages: list[str] = []
        desired = [item("Deployment", "gateway"), item("ConfigMap", "app-config-abc")]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "release.yaml"
            path.write_text(yaml.safe_dump_all(desired))
            with (
                patch.object(release, "guard"),
                patch.object(release, "render", return_value=path.read_text()),
                patch.object(release, "kube", return_value="kubernetes.io/tls"),
                patch.object(release, "snapshot", return_value={}),
                patch.object(
                    release, "apply", side_effect=lambda *a, **k: stages.append("apply") or ""
                ),
                patch.object(release, "watch", side_effect=lambda _: stages.append("watch")),
                patch.object(release, "smoke", side_effect=lambda _: stages.append("smoke") or []),
            ):
                release.deploy(path, SHA, ORIGIN)
        self.assertEqual(stages, ["apply", "apply", "watch", "smoke", "apply"])

    def test_stale_release_artifact_cannot_probe_or_change_cluster(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "release.yaml"
            artifact.write_text("old release")
            with (
                patch.object(release, "render", return_value="new release"),
                patch.object(release, "guard") as guard,
            ):
                with self.assertRaisesRegex(ValueError, "does not match"):
                    release.deploy(artifact, SHA, ORIGIN)
                guard.assert_not_called()

    def test_failed_server_dry_run_never_writes(self) -> None:
        desired = [item("Deployment", "gateway"), item("ConfigMap", "app-config-abc")]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "release.yaml"
            path.write_text(yaml.safe_dump_all(desired))
            with (
                patch.object(release, "guard"),
                patch.object(release, "render", return_value=path.read_text()),
                patch.object(release, "kube", return_value="kubernetes.io/tls"),
                patch.object(release, "apply", side_effect=ValueError("admission failed")) as apply,
                patch.object(release, "restore") as rollback,
            ):
                with self.assertRaisesRegex(ValueError, "admission"):
                    release.deploy(path, SHA, ORIGIN)
                self.assertTrue(apply.call_args.kwargs["dry_run"])
                apply.assert_called_once()
                rollback.assert_not_called()

    def test_smoke_failure_leaves_no_promoted_marker(self) -> None:
        desired = [item("Deployment", "gateway"), item("ConfigMap", "app-config-abc")]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "release.yaml"
            path.write_text(yaml.safe_dump_all(desired))
            with (
                patch.object(release, "guard"),
                patch.object(release, "render", return_value=path.read_text()),
                patch.object(release, "kube", return_value="kubernetes.io/tls"),
                patch.object(release, "snapshot", return_value={}),
                patch.object(release, "apply", return_value="") as apply,
                patch.object(release, "watch"),
                patch.object(release, "restore", return_value=[]) as rollback,
                patch.object(release, "smoke", side_effect=ValueError("readiness failed")),
            ):
                with self.assertRaisesRegex(ValueError, "readiness"):
                    release.deploy(path, SHA, ORIGIN)
                self.assertEqual(apply.call_count, 2)
                self.assertEqual(
                    rollback.call_args.args[0][-1]["metadata"]["name"], "a10-delivered-release"
                )

    def test_restore_uses_observed_revision_and_preserves_data(self) -> None:
        gateway = item("Deployment", "gateway")
        old = {
            **gateway,
            "metadata": {
                **gateway["metadata"],
                "annotations": {"deployment.kubernetes.io/revision": "4"},
            },
        }
        created = item("ConfigMap", "app-config-new")
        data = [item("PersistentVolumeClaim", "pgdata"), item("Job", "model-import")]
        with (
            patch.object(release, "kube", return_value="") as api,
            patch.object(release, "apply") as apply,
            patch.object(release, "watch") as watch,
        ):
            failure = release.restore([gateway, created, *data], {("Deployment", "gateway"): old})
        self.assertEqual(failure, [])
        self.assertEqual(
            api.call_args_list,
            [
                call("delete", "configmap/app-config-new", "--ignore-not-found", "--wait=false"),
                call("rollout", "undo", "deployment/gateway", "--to-revision=4"),
            ],
        )
        apply.assert_called_once_with([gateway])
        watch.assert_called_once_with([gateway])


class SmokeTest(unittest.TestCase):
    def test_rejects_redirects_and_unsafe_origins(self) -> None:
        for bad in ("http://idea-validator.local", "https://host.invalid", f"{ORIGIN}/api"):
            with self.assertRaises(ValueError):
                smoke.validate_origin(bad)
        smoke.validate_origin(ORIGIN)


class NightlyTest(unittest.TestCase):
    def job(self) -> dict:
        return {
            **item("Job", "eval"),
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "eval", "envFrom": [{"configMapRef": {"name": "app-config"}}]}
                        ],
                        "volumes": [{"name": "baseline", "configMap": {"name": "eval-baseline"}}],
                    }
                }
            },
        }

    def test_absent_z10_inputs_report_exact_missing_paths(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(ValueError, "baseline.json"),
        ):
            nightly.prerequisites(Path(directory))

    def test_job_uses_accepted_config_and_matching_image(self) -> None:
        job, config = nightly.prepare(
            self.job(), {"fake": False}, SHA, "5", "owner", "app-config-abcd"
        )
        self.assertEqual(job["metadata"]["name"], config["metadata"]["name"])
        body = job["spec"]["template"]["spec"]
        self.assertEqual(
            body["containers"][0]["image"], "ghcr.io/owner/idea-validator-evaluation:aaaaaaa"
        )
        self.assertEqual(
            body["containers"][0]["envFrom"][0]["configMapRef"]["name"], "app-config-abcd"
        )
        self.assertEqual(body["volumes"][0]["configMap"]["name"], config["metadata"]["name"])

    def test_mismatched_checkout_never_creates_job(self) -> None:
        with (
            patch.object(nightly, "prerequisites", return_value=(self.job(), {})),
            patch.object(nightly, "guard"),
            patch.object(nightly, "kube", return_value='{"data":{"revision":"different"}}') as api,
        ):
            with self.assertRaisesRegex(ValueError, "accepted"):
                nightly.run_nightly(SHA, "1", Path("unused"), 5)
            self.assertEqual(api.call_args.args[:2], ("get", "configmap/a10-delivered-release"))
            api.assert_called_once()

    def test_report_is_archived_and_regression_stays_failure(self) -> None:
        baseline = {"kind": "eval", "fake": False}
        marker = {"data": {"revision": SHA, "app-config": "app-config-abc"}}
        pod = {
            "items": [
                {
                    "status": {
                        "containerStatuses": [
                            {"name": "eval", "state": {"terminated": {"exitCode": 1}}},
                        ]
                    }
                }
            ]
        }
        report_line = "REPORT_JSON " + json.dumps({**baseline, "metrics": {"agreement": 0.5}})
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "report.json"
            with (
                patch.object(nightly, "prerequisites", return_value=(self.job(), baseline)),
                patch.object(nightly, "guard"),
                patch.object(nightly, "wait", return_value="Failed"),
                patch.object(
                    nightly,
                    "kube",
                    side_effect=[json.dumps(marker), "", "", "", report_line, json.dumps(pod), ""],
                ),
            ):
                self.assertEqual(nightly.run_nightly(SHA, "1", out, 5), 1)
            self.assertEqual(json.loads(out.read_text())["metrics"]["agreement"], 0.5)

    def test_cli_differentiates_missing_prerequisites(self) -> None:
        args = [
            sys.executable,
            "-m",
            "ci.delivery.nightly",
            "--revision",
            SHA,
            "--build-number",
            "1",
            "--report",
            "/dev/null",
        ]
        if (release.ROOT / "eval/results/baseline.json").exists():
            self.skipTest("Z10 inputs are present")
        output = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(output.returncode, 2)
        self.assertIn("Nightly evaluation prerequisites missing", output.stdout)
