#!/usr/bin/env bash
set -euo pipefail
if (( $# > 1 )); then
    printf 'Usage: %s [--dry-run|--push]\n' "$0" >&2
    exit 2
fi
mode=${1:---dry-run}
case "$mode" in
    --dry-run|--push) ;;
    *) printf 'Usage: %s [--dry-run|--push]\n' "$0" >&2; exit 2 ;;
esac

cd "$(dirname "$0")/.."
owner=${GHCR_OWNER:-zain-shykh}
owner=${owner,,}
if [[ ! "$owner" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
    printf 'GHCR_OWNER must be a valid GitHub owner name.\n' >&2
    exit 2
fi
if [[ "$mode" == --push && -n "$(git status --porcelain)" ]]; then
    printf 'Commit the working tree before publishing a revision tag.\n' >&2
    exit 1
fi
sha=$(git rev-parse --short=7 HEAD)
python=python3
if [[ -x .venv/bin/python ]]; then
    python=.venv/bin/python
fi
images=$("$python" scripts/image_matrix.py --tsv)
tags=()
while IFS=$'\t' read -r name dockerfile context; do
    tag="ghcr.io/$owner/idea-validator-$name:$sha"
    printf '%s <- %s (context %s, GIT_SHA=%s)\n' "$tag" "$dockerfile" "$context" "$sha"
    if [[ "$mode" == --push ]]; then
        docker build --build-arg "GIT_SHA=$sha" -f "$dockerfile" -t "$tag" "$context"
        tags+=("$tag")
    fi
done <<< "$images"

for tag in "${tags[@]}"; do
    docker push "$tag"
done
