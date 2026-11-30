import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ci.delivery.release import ROOT

MOCK = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["A10_DOCKER_TRACE"], "a") as out:
    print(json.dumps(args), file=out)
if args[:2] == ["volume", "create"]:
    print("mock-cache")
elif args[0] == "save":
    print("mock image stream")
elif args[0] == "run":
    sys.stdin.read()
    sys.exit(int(os.environ["A10_SCAN_EXIT"]))
"""


class PublishTest(unittest.TestCase):
    def rehearsal(self, scan_code: int) -> tuple[int, list]:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            root = work / "candidate"
            scripts = root / "scripts"
            scripts.mkdir(parents=True)
            for name in ("push_images.sh", "image_matrix.py"):
                shutil.copy(ROOT / "scripts" / name, scripts / name)
            for service in ("first", "second"):
                path = root / "services" / service
                path.mkdir(parents=True)
                (path / "Dockerfile").write_text("FROM scratch\n")
            for command in (
                ["git", "init", "-q"],
                ["git", "add", "."],
                [
                    "git",
                    "-c",
                    "user.email=demo@example.invalid",
                    "-c",
                    "user.name=Demo",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-qm",
                    "Test source images",
                ],
            ):
                subprocess.run(command, cwd=root, check=True)
            docker = work / "docker"
            docker.write_text(MOCK)
            docker.chmod(0o755)
            trace = work / "calls"
            output = subprocess.run(
                ["bash", str(scripts / "push_images.sh"), "--push"],
                env={
                    **os.environ,
                    "PATH": f"{work}:{os.environ['PATH']}",
                    "A10_DOCKER_TRACE": str(trace),
                    "A10_SCAN_EXIT": str(scan_code),
                },
                capture_output=True,
                text=True,
                check=False,
            )
            return output.returncode, [json.loads(line) for line in trace.read_text().splitlines()]

    def test_build_and_all_scans_precede_upload(self) -> None:
        code, trace = self.rehearsal(0)
        actions = [entry[0] for entry in trace]
        self.assertEqual(code, 0)
        self.assertEqual(actions[:2], ["build", "build"])
        self.assertEqual(actions[-3:], ["push", "push", "volume"])
        self.assertEqual(actions.count("run"), 2)

    def test_critical_scan_blocks_publication(self) -> None:
        code, trace = self.rehearsal(1)
        self.assertEqual(code, 1)
        self.assertNotIn("push", [entry[0] for entry in trace])
