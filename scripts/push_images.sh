#!/usr/bin/env bash
set -euo pipefail
if (( $# > 1 )); then
    printf 'Usage: %s [--dry-run|--build|--scan|--publish|--push]\n' "$0" >&2
    exit 2
fi
mode=${1:---dry-run}
case "$mode" in
    --dry-run|--build|--scan|--publish|--push) ;;
    *) printf 'Usage: %s [--dry-run|--build|--scan|--publish|--push]\n' "$0" >&2; exit 2 ;;
esac

cd "$(dirname "$0")/.."
owner=${GHCR_OWNER:-zain-shykh}
owner=${owner,,}
if [[ ! "$owner" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
    printf 'GHCR_OWNER must be a valid GitHub owner name.\n' >&2
    exit 2
fi
if [[ "$mode" != --dry-run && -n "$(git status --porcelain)" ]]; then
    printf 'Commit the working tree before publishing a revision tag.\n' >&2
    exit 1
fi
revision=$(git rev-parse HEAD)
sha=${revision:0:7}
python=python3
if [[ -x .venv/bin/python ]]; then
    python=.venv/bin/python
fi
images=$("$python" scripts/image_matrix.py --tsv)
# Shared CI scanner revision. Scan tar streams stay inside the disposable scanner.
scanner=aquasec/trivy:0.69.3@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c
tags=()
while IFS=$'\t' read -r name dockerfile context; do
    tag="ghcr.io/$owner/idea-validator-$name:$sha"
    printf '%s <- %s (context %s, GIT_SHA=%s)\n' "$tag" "$dockerfile" "$context" "$sha"
    if [[ "$mode" == --build || "$mode" == --push ]]; then
        docker build --build-arg "GIT_SHA=$sha" -f "$dockerfile" -t "$tag" "$context"
    fi
    tags+=("$tag")
done <<< "$images"

if [[ "$mode" == --scan || "$mode" == --push ]]; then
    cache=$(docker volume create --label app.kubernetes.io/part-of=idea-validator)
    trap 'docker volume rm "$cache" >/dev/null' EXIT
    for tag in "${tags[@]}"; do
        # Jenkins and its Docker daemon can have different filesystems.
        docker save "$tag" | docker run --rm -i --entrypoint sh \
            -v "$cache:/root/.cache/trivy" "$scanner" -ec \
            'cat > /tmp/image.tar; exec trivy image --input /tmp/image.tar --scanners vuln --severity CRITICAL --exit-code 1'
    done
fi

if [[ "$mode" == --publish || "$mode" == --push ]]; then
    for tag in "${tags[@]}"; do
        docker push "$tag"
    done
fi
