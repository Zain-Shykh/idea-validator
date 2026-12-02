"""Same-origin TLS smoke against the delivered UI and Gateway."""

import json
import re
from typing import cast
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


def validate_origin(origin: str) -> None:
    endpoint = urlsplit(origin)
    if (
        endpoint.scheme != "https"
        or endpoint.hostname != "idea-validator.local"
        or endpoint.username
        or endpoint.password
        or endpoint.path not in ("", "/")
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("Set A10_SMOKE_URL to the dedicated HTTPS idea-validator.local origin")


def smoke(origin: str) -> list[str]:
    validate_origin(origin)
    origin = origin.rstrip("/")
    client = build_opener(ProxyHandler({}), NoRedirect())
    observed = []

    def get(path: str, expected: int = 200) -> str:
        try:
            with client.open(Request(origin + path), timeout=10) as response:
                code, payload = response.status, cast(bytes, response.read(2_000_000)).decode()
        except HTTPError as exc:
            code, payload = exc.code, ""
        if code != expected:
            raise ValueError(f"{path}: expected HTTP {expected}, received {code}")
        observed.append(f"{path} HTTP {code}")
        return payload

    html = get("/")
    asset = re.search(r'src="(/assets/[A-Za-z0-9_.-]+\.js)"', html)
    if not asset or 'src="/config.js"' not in html:
        raise ValueError("Expected the built A9 UI and runtime config script")
    get(asset[1])
    config = get("/config.js")
    match = re.fullmatch(r"window\.ideaValidator = (\{.*\});\s*", config)
    if not match or json.loads(match[1]) != {"apiBase": "/api", "demoMode": False}:
        raise ValueError("Expected real UI mode and the same-origin /api base")
    for path, status in (("/api/health", "ok"), ("/api/ready", "ready")):
        if json.loads(get(path)).get("status") != status:
            raise ValueError(f"{path}: invalid health response")
    get("/api/profile", 401)
    get("/api/internal/ideas", 404)
    return observed
