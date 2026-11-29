#!/usr/bin/env bash
set +x
set -euo pipefail

if (( $# < 1 || $# > 2 )) || [[ -z "$1" ]]; then
    printf 'Usage: %s <current-project-context> [env-file]\n' "$0" >&2
    exit 2
fi
context=$1
env_file=${2:-.env}
namespace=idea-validator
cd "$(dirname "$0")/.."

if [[ ! -r "$env_file" ]]; then
    printf 'Cannot read the specified env file.\n' >&2
    exit 1
fi
if [[ "$(kubectl config current-context)" != "$context" ]]; then
    printf 'Refusing to write Secrets. Switch to the specified project context first.\n' >&2
    exit 1
fi
project=$(kubectl --context "$context" get namespace "$namespace" \
    -o 'jsonpath={.metadata.labels.app\.kubernetes\.io/part-of}')
if [[ "$project" != "$namespace" ]]; then
    printf 'Refusing to write Secrets. Apply the labeled project namespace first.\n' >&2
    exit 1
fi

# Send manifests over stdin. Do not echo Secret values, annotate them client-side, or
# forward kubectl errors, which can include object contents.
manifest=$(.venv/bin/python - "$env_file" "$namespace" <<'PY'
import json
import sys
from base64 import b64encode

from dotenv import dotenv_values

env = dotenv_values(sys.argv[1], interpolate=False)
groups = {
    "db": ("POSTGRES_PASSWORD",),
    "redis": ("REDIS_PASSWORD",),
    "jwt": ("JWT_SECRET",),
    "api-keys": (
        "GEMINI_API_KEY", "GITHUB_TOKEN", "PRODUCTHUNT_TOKEN",
        "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET",
    ),
}
missing = [key for name, keys in groups.items() if name != "api-keys" for key in keys
           if not env.get(key)]
if missing:
    sys.exit(f"Missing required keys: {', '.join(missing)}")

items = []
for name, keys in groups.items():
    items.append({
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "namespace": sys.argv[2]},
        "type": "Opaque",
        "data": {key: b64encode(value.encode()).decode()
                 for key in keys if (value := env.get(key))},
    })
json.dump({"apiVersion": "v1", "kind": "List", "items": items}, sys.stdout)
PY
)
if printf '%s' "$manifest" | kubectl --context "$context" --namespace "$namespace" \
    apply --server-side --field-manager=idea-validator-a0 -f - >/dev/null 2>&1; then
    printf 'Applied db, redis, jwt and api-keys in namespace idea-validator.\n'
else
    printf 'Secret provisioning failed. Check input and Secret permissions in the project namespace.\n' >&2
    exit 1
fi
