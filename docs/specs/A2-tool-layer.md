# A2 — Tool Layer

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a2-tool-layer` |
| Status | In review (draft) |
| Issue | #31 |
| Requirements | M5-1–8, API-I1, ETH-1/2/5, AO-2, K8S-7/10 |
| Architecture | §§7.2, 10, 15–17, 21 |
| Base | Open A1 #30 at `ef0e2ae3c0ff51b21fdca132242cc2222cd2d44e`, including A0 #28 |

## Part A — Specification

### Objective and scope

Turn the Z0 Tools contracts into the controlled internal egress interface. Serve bounded public HN, GitHub and YC reads and the configured Gemini aliases. A3 owns connector scheduling, optional OAuth integrations and provenance storage. A4 owns ingestion.

### Acceptance

| Requirement | Proof |
|---|---|
| M5-1/2/4/8, ETH-1 | Tools route fixtures prove approved source access, address and redirect denial, and closed failure on unavailable robots policy. |
| M5-3/5/6, ETH-2/5 | Fixtures prove rate limits, cache identity, size limits and sanitisation with legitimate content retained. |
| AO-2 | Fixtures verify page/step/token/cost admission, no provider call when denied, accounted zero-work cache hits and visible unknown accounting failures. |
| M5 LLM proxy | Actual `common.llm.LLMClient` against ASGI plus an injected provider, and a separately authorized Gemini smoke. |
| K8S-7/10 | Strict render and the context-checked live `scripts/netpol_test.sh`. |

### Interfaces and assumptions

Retain the Z0 response schemas. Neither request identifies workflow, so use the smallest configured workflow caps and the applicable per-action caps. Caller-side approval does not expand those caps. Required numerical LLM usage fields cannot express unknown usage. Return a typed error and retain the reservation if accounting is ambiguous. Direct-mode and full agent behavior stay with their owners. Fetches use public credentials-free source routes. The optional Product Hunt GraphQL and Reddit OAuth workflows require separate review with A3.

### Failure behavior

Destination policy never falls back to unrestricted fetch. No provider retries on ambiguous failures. The common gateway client's repeated HTTP delivery uses the same idempotency key. Cache and accounting run in a single service process for A2. Live egress proof needs the project Calico host.

## Part B — Plan

1. Define connector and model policy in config, implement the fetch boundary, and test real request shapes.
2. Add model routing, accounting, idempotency and provider fixtures through the actual shared client.
3. Mount Tools config and the Gemini Secret, add focused egress policy and bounded Calico check.
4. Run independent review, regression tests, schema and hosted image checks. Record external and cluster limits, then open a stacked draft if live acceptance remains pending.

## Part C — Implementation and evidence

### Behavior and decisions

- `tools/policy.py` validates the connector, exact host, paths and query keys before dialing. It rejects special DNS addresses, pins the dial to the selected IP, and uses the source hostname for Host and SNI. Redirects stay on that host and repeat policy checks.
- `tools/fetch.py` uses HTTPS only with an eight-second per-attempt deadline and at most three page attempts, including redirects. Keep 4 MB maximum upstream bytes. Retry eligible 5xx responses with source pacing. Honor numeric cooldown and return typed 429 immediately for source throttle. YC robots decisions are cached for 24 hours. A confirmed 404 means no policy, while unavailable or invalid policy fails closed. Successful anonymous fetches cache for 15 minutes by connector, canonical URL/query, mode and byte limit. Cache hits recheck the final robots path and incur no pages or paid steps.
- `tools/chat.py` fixes the Gemini recipient to Google's HTTPS API and allows configured aliases only. Gemini allows 15 calls/minute and two in flight. The budget ledger reserves estimated input tokens (UTF-8 bytes including framing, divided by three and rounded up) plus requested output at the bundled model rates. Successful calls settle from measured usage and LiteLLM's catalog-based USD estimate. The estimate is separate from actual billing.
- Current caps are the minimum configured run limits of 20 pages, 40 steps, 60,000 tokens and USD 0.10, plus 8,000 tokens and USD 0.02 for a single LLM action. Ambiguous outcomes retain their reservation. A typed error preserves uncertainty. Successful temperature-zero responses cache for 15 minutes scoped to the run and full request. A cache hit returns zero new tokens and cost. A matching idempotency key replays the prior response or saved typed error without another provider invocation. Local slot and rate-window rejections can retry the same key. Delivery records are bounded and expire after ten minutes.
- Accounting is single-process for this phase. Tools uses one replica and Recreate updates. A restart resets the in-memory ledger and caches. It refuses new run IDs when its bounded ledger is full. Workflow-specific caps, approved increases and durable or replicated accounting need coordinated future work.
- Raw Gemini response metadata is checked before LiteLLM defaults can mask missing token counts. Tools traces carry bounded result metadata only. Metrics account actual provider work without duplicating M13's caller-side accounting.

### Separate test pass and fixes

The independent review exercised DNS pinning, robots denial, live caller semantics against in-process fixtures, provider throttling and zero-call budget denial. A mocked actual LiteLLM exchange exposed the missing `/v1beta` prefix and a partial-usage misclassification. The fixes also recheck cached redirect destinations after robots changes, use unambiguous delivery keys, stop new work after an over-action settlement, and enforce GitHub's hourly budget. Tools suppresses outbound query logging.

### Test evidence

| Command or check | Actual result |
|---|---|
| `.venv/bin/python -m pytest -q` | 1,853 passed, 6 deselected in 327.84 s. A1 baseline was 1,822 passed and 6 deselected. |
| `.venv/bin/python -m pytest -q services/tools/tests services/gateway/tests` | 52 passed. Includes denied destinations, redirects, robots, source rate/size, cache isolation, unknown usage, provider failures and two measured caller repair attempts. |
| `test_common_client_success_repair_and_paid_usage_cache`, `test_litellm_gemini_adapter_hits_only_configured_mock_recipient` | Actual shared client through ASGI, plus a real LiteLLM adapter using a mock HTTPS transport. Verified full Gemini request path, scoped key, and typed failure for partial usage. |
| `test_budget_and_alias_denials_make_zero_provider_calls` | Unsupported alias and budget denial made zero calls and took no provider RPM quota. |
| Ruff lint and format, `.venv/bin/python -m mypy libs services` | Pass. 275 formatted files, 128 typed source files. |
| `.venv/bin/python scripts/check_registry.py`, `.venv/bin/python -m common.contracts.export --check` | Pass. 17 entries and current schemas. |
| `docker compose config --quiet`, `KUBECONFORM=.venv/a0-tools/kubeconform scripts/validate_manifests.sh`, `bash -n scripts/netpol_test.sh` | Pass. 55 strict valid manifests, zero skipped. |
| `A1_SMOKE_IMAGE_TAG=a1-local-smoke-v2 scripts/smoke_a1.sh` | Pass. UI 202, status 200, forged access 404, real M3 and M11 verdict hops and a schema-valid card. The disposable project was removed. |
| Live source | One approved Firebase `/v0/maxitem.json` GET through the running ASGI route returned Tools and upstream HTTP 200. The sanitized result parsed to a JSON integer. Other source tests used fixtures. |
| Gemini live | Pending. No configured Gemini credential in the workspace. The opt-in command is in setup §7. |
| Calico live | Pending. `minikube -p idea-validator status` returned profile not found. Run `scripts/netpol_test.sh` on the dedicated project host. |

### Handoff

A2 uses the open A1 base. Dry merges with Z9–Z11 identify common conflicts in pytest/type paths and shared progress docs. Z10/Z11 also overlap setup. Keep both tracks' test paths, A1 image pins and A2 Tools policy and configuration. A3 should use the approved route table in setup §7, preserve the initiating URL and final `Content-Location`, retain fetched time and safety flags, and build its own collection and scheduling decisions. Zain can opt into `LLM_BACKEND=gateway` through the same `common.llm` interface.

### Review follow-up for PR #32

The LLM byte limit is separate from the estimated token reservation.
Regression tests use the versioned Ideator and Gap Analyst prompts,
their real response schemas, and eight bounded quotes. They verify
actual usage settles the reservation and an over-cap settlement stops
further calls. A slot waits up to four seconds within the default M8
timeout. Local concurrency and rate-window rejections remain retryable
with the same key, while provider throttling still replays the saved
outcome. JSON strings that are complete HTTP(S) URLs preserve query
parameters and still go through the control-character and injection
scans.

Workflow/approval context, the 8,192-run ledger lifetime and the
cross-owner injection ops-event contract remain follow-ups. Gemini and
Calico still require their live environments.

The dev overlay pins Tools to `b36ebbc`. Load that build locally before
using the overlay on Minikube if the tag is unavailable in GHCR.
