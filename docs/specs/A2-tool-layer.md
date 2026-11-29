# A2 — Tool Layer

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a2-tool-layer` |
| Status | In progress |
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
