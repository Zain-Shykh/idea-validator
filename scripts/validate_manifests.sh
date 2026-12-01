#!/usr/bin/env bash
set -euo pipefail

# Optional manifest path, or render the dev, seed, A7, A8, A9 and A10 overlays to stdin.
validate() {
    "${KUBECONFORM:-kubeconform}" -strict -summary -kubernetes-version 1.37.0 \
        -schema-location 'https://raw.githubusercontent.com/yannh/kubernetes-json-schema/e62c03bd5a52fd34ff6ac28d083e2a300e0ae7c1/{{.NormalizedKubernetesVersion}}-standalone{{.StrictSuffix}}/{{.ResourceKind}}{{.KindSuffix}}.json' \
        "$@"
}

if (( $# )); then
    validate "$@"
else
    {
        kubectl kustomize k8s/overlays/dev &&
            printf '\n---\n' &&
            kubectl kustomize k8s/overlays/dev/seed &&
            printf '\n---\n' &&
            kubectl kustomize k8s/overlays/a7 &&
            printf '\n---\n' &&
            kubectl kustomize k8s/overlays/a8 &&
            printf '\n---\n' &&
            kubectl kustomize k8s/overlays/a9 &&
            printf '\n---\n' &&
            kubectl kustomize k8s/overlays/a10
    } | validate
fi
