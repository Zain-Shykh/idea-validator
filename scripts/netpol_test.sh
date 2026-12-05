#!/usr/bin/env bash
set -euo pipefail

context=idea-validator
namespace=idea-validator
if [[ "$(kubectl config current-context)" != "$context" ]]; then
    printf 'Select the dedicated idea-validator context first.\n' >&2
    exit 1
fi
kube=(kubectl --context "$context" --namespace "$namespace" --request-timeout=20s)
label=$("${kube[@]}" get namespace "$namespace" -o 'jsonpath={.metadata.labels.app\.kubernetes\.io/part-of}')
if [[ "$label" != "$namespace" ]]; then
    printf 'Expected the labeled idea-validator namespace.\n' >&2
    exit 1
fi

for name in tools kb; do
    "${kube[@]}" rollout status "deployment/$name" --timeout=15s
    timeout 60s "${kube[@]}" exec -i "deployment/$name" -- python - "$name" <<'PY'
import errno
import http.client
import socket
import sys

host = "hacker-news.firebaseio.com"
# Resolve both sides independently so a DNS failure cannot masquerade as denial.
socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
client = http.client.HTTPSConnection(host, timeout=5)
try:
    client.request("GET", "/v0/maxitem.json", headers={
        "User-Agent": "IdeaValidatorBot/1.0 (+https://github.com/Zain-Shykh/idea-validator)"
    })
    status = client.getresponse().status
except OSError as error:
    blocked = (TimeoutError, ConnectionRefusedError, ConnectionResetError, PermissionError)
    # ENETUNREACH: the IPv6 address of a pod that has no IPv6 route
    if not isinstance(error, blocked) and error.errno != errno.ENETUNREACH:
        raise
    if sys.argv[1] == "tools":
        raise SystemExit("Tools could not reach the approved endpoint")
    print("kb: DNS succeeded and outbound HTTPS was denied")
else:
    if sys.argv[1] != "tools" or status != 200:
        raise SystemExit(f"{sys.argv[1]}: unexpected HTTP {status}")
    print("tools: approved endpoint returned HTTP 200")
finally:
    client.close()
PY
done
