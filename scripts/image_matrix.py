"""Discover tracked source images, for CI and delivery, from the repository root."""

import argparse
import json
import re
import subprocess
from pathlib import Path, PurePosixPath


def source_images() -> list[dict[str, str]]:
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "services/", "jobs/"], text=True
    )
    images: dict[str, str] = {}
    for path in sorted(set(tracked.split("\0"))):
        parts = PurePosixPath(path).parts
        if len(parts) < 3 or parts[-1] != "Dockerfile":
            continue
        # This artifact has its own release workflow and requires an external model.gguf.
        if path == "jobs/finetune/model-image/Dockerfile":
            continue
        name = "-".join(parts[1:-1])
        if not all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", part) for part in parts[1:-1]):
            raise ValueError(f"unsupported source image path: {path}")
        if name in images or not Path(path).is_file():
            raise ValueError(f"duplicate name or missing Dockerfile: {path}")
        images[name] = path
    if not images:
        raise ValueError("no tracked source Dockerfiles")
    return [
        {"name": name, "dockerfile": dockerfile, "context": "."}
        for name, dockerfile in images.items()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsv", action="store_true", help="emit name, Dockerfile and context")
    args = parser.parse_args()
    images = source_images()
    if args.tsv:
        for image in images:
            print(image["name"], image["dockerfile"], image["context"], sep="\t")
    else:
        print(json.dumps({"include": images}, separators=(",", ":")))


if __name__ == "__main__":
    main()
