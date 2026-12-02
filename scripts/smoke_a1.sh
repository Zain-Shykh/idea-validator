#!/usr/bin/env bash
set +x
set -euo pipefail

cd "$(dirname "$0")/.."
project="idea-validator-a1-$(openssl rand -hex 5)"
export IMAGE_TAG="${A1_SMOKE_IMAGE_TAG:-$project}"
build=(--build)
if [[ -n "${A1_SMOKE_IMAGE_TAG:-}" ]]; then
    build=(--no-build)
fi
export COMPOSE_PARALLEL_LIMIT=${COMPOSE_PARALLEL_LIMIT:-2}
export REDIS_PASSWORD
REDIS_PASSWORD=$(openssl rand -hex 24)
compose=(docker compose --env-file /dev/null -p "$project" -f docker-compose.yml
    -f scripts/compose.a1-smoke.yml)
trap '"${compose[@]}" down --volumes' EXIT
printf 'A1 disposable project %s\n' "$project"
"${compose[@]}" config --quiet
"${compose[@]}" up -d "${build[@]}" --wait --wait-timeout 120     ui gateway profile kb scouts critic orchestrator verdict redis
"${compose[@]}" ps --status running --services
origin="http://$("${compose[@]}" port ui 8080)"
result=$(.venv/bin/python scripts/smoke_a1.py http "$origin")
printf '%s\n' "$result"
run_id=$(printf '%s' "$result" | .venv/bin/python -c 'import json, sys; print(json.load(sys.stdin)["run_id"])')
"${compose[@]}" logs --no-color --no-log-prefix orchestrator verdict |
    .venv/bin/python scripts/smoke_a1.py trace "$run_id"
