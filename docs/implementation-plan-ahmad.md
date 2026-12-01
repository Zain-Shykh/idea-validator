# Ahmad’s implementation plan

Sources: [Work distribution](work-distribution.md) §4 and [workflow](workflow.md) §7.

| Phase | Objective | Status |
|---|---|---|
| A0 | Platform bootstrap | In review (draft) |
| A1 | Walking skeleton of Ahmad's 7 services (ui, gateway, profile, scouts, tools, kb, analyst) | In review (draft) |
| A2 | M5 Tool Layer | In review (draft) |
| A3 | M4 Scouts | Draft PR #33. Calico Job acceptance pending. |
| A4 | M6 KB + M6i ingestion | In review. Local S3 corpus and seed verified. Calico Jobs pending. |
| A5 | Retrieval evaluation | Provisional comparison scored. Independent human judgments and CI activation pending. |
| A6 | M7 Niche & Trend Analyst | In progress |
| A7 | M2 Profile/Session/Cache | Draft PR #41. Calico runtime acceptance pending. |
| A8 | M1 Gateway | Stacked on A7. Local acceptance verified. Calico runtime pending. |
| A9 | M1 UI (React + Vite + TS) | Stacked on A8. Local UI acceptance verified. |
| A10 | M14 delivery hardening | Local delivery rehearsals verified. Live Calico and Z10 inputs pending. |
| A11 | Report + submission (shared) | Ahmad’s working report and local evidence ready for review. Live and shared sign-off pending. |

## A0 — Platform bootstrap

- Requirements: GIT-1, CI-1..6, JEN-3/4, LOC-1/2, K8S-7 (skeleton)
- Inputs: nothing
- Handoff: cluster + CI for everyone (S2)
- Planned scope: Platform bootstrap: minikube + Calico profile, namespace, Kustomize base, default-deny NetworkPolicies skeleton, root `docker-compose.yml` (Postgres-pgvector + Redis), GitHub Actions `pr-checks` (lint/type/test/build matrix/Trivy/kubeconform), required checks on `main`, Jenkins container + Jenkinsfile skeleton, GHCR push script
- Status: In review (draft, admin and live platform evidence pending)
- Spec: [A0 platform bootstrap](specs/A0-platform-bootstrap.md)
- Branch: `feat/a0-platform-bootstrap`
- Acceptance: PR gates, isolated data-store tests, schema validation, scoped cluster smoke, and delivery setup evidence.

| Date | Progress |
|---|---|
| 2026-11-29 | Started from fresh origin/main at `f5bf4dee2a0655f4f62cc313bda10084d4d02e08`. |
| 2026-11-29 | Completed local baseline, six isolated store integration tests, manifest/schema tests, Jenkins image build, and draft handoff in issue [#27](https://github.com/Zain-Shykh/idea-validator/issues/27). See spec Part C. |

## A1 — Walking skeleton of Ahmad's 7 services (ui, gateway, profile, scouts, tools, kb, analyst)

- Status in review. Live S2 verification is pending.
- Branch `feat/a1-walking-skeleton` based on open A0 #28 at `6bc56d4`
- [Specification](specs/A1-walking-skeleton.md)

| Date | Progress |
|---|---|
| 2026-11-29 | Branched from the verified A0 head and traced the S2 path through the current orchestrator. |
| 2026-11-29 | Seven service packages, isolated Compose smoke and local checks passed. Patched the UI image after the initial hosted Trivy failure and repeated the Compose smoke. Full S2 needs the dedicated Calico host. See the spec test report. |


- Requirements: GEN-8, DOCK-1..3, K8S-1/5
- Inputs: Z0 contracts
- Handoff: S2
- Planned scope: Walking skeleton of Ahmad's 7 services (ui, gateway, profile, scouts, tools, kb, analyst): `/health`, `/ready`, stub endpoints, Dockerfiles, manifests

## A2 — M5 Tool Layer

- In review with live Gemini and Calico pending.
- [Spec and evidence](specs/A2-tool-layer.md)
- Branch `feat/a2-tool-layer`, based on open A1 #30 at `ef0e2ae`.

| Date | Progress |
|---|---|
| 2026-11-29 | Added the Tool Layer routes, provider accounting and scoped egress. Reviewed wire fixtures, policy and A1 compatibility. |


- Requirements: M5-1..8, ETH-1/2/5, AO-2, K8S-7/10
- Inputs: —
- Handoff: Zain switches to `LLM_BACKEND=gateway`
- Planned scope: M5 Tool Layer: `/fetch` (allow-list, robots, rate limit, cache, sanitiser, budgets) + `/llm/chat` (LiteLLM, aliases, limiter, cache, cost) + `tools-internet-egress` NetworkPolicy + `netpol_test.sh`

## A3 — M4 Scouts

- Requirements: M4-1..4, ETH-1..4
- Inputs: A2 Tools approved public fetch policy and Z0 contracts.
- Delivered: HN, GitHub and YC through Tools, shared on-demand collector and three CronJobs.
- Handoff: A4 ships a durable KB `POST /ingest` for shared RawItem records. Default publishing remains disabled. See the [A3 test report](specs/A3-scouts.md) and [setup](setup.md#a3-scouts-and-the-a4-receiver).

| Date | A3 progress |
|---|---|
| 2026-11-29 | Spec and plan committed against A2. |
| 2026-11-29 | All three connectors implemented. Independent test pass, built Job commands, manifest gate and bounded live fetches verified. Draft [PR #33](https://github.com/Zain-Shykh/idea-validator/pull/33) links [issue #34](https://github.com/Zain-Shykh/idea-validator/issues/34); Calico acceptance pending. |

## A4 — M6 KB + M6i ingestion

- Requirements: M6-1..5/7, M6i-1..4, ETH-6, DATA-1/3
- Inputs: reviewed A3 Tools/Scout contract and three-source staged collection.
- Handoff: [S3 evidence and seed instructions](setup.md#a4-knowledge-base-and-z9-evidence). Z5, Z6 and Z9 can use real KB with the seeded snapshot. A5 owns retrieval judgments and the gate.
- Planned scope: M6 KB + M6i ingestion: `kb` schema + Alembic, dedupe/chunk/embed/index, idempotent upserts, ≥ 1,500 cards from ≥ 3 sources, snapshot + seed Job, `/search` hybrid + rerank + filters, `/evidence`, `/stats`

| Date | A4 progress |
|---|---|
| 2026-11-29 | Spec and plan committed. Recovered nine A4 files and eighteen staging files after interruption. |
| 2026-11-29 | Migrated disposable pgvector, verified Scout ingestion and current clients, indexed 1,648 searchable cards from three sources, and verified clean/repeat seed. |

## A5 — Retrieval evaluation

- Requirements: M6-6, EVAL-5, CI-4
- Inputs: —
- Handoff: —
- Pilot: [24-query blinded sheet and four-method run](../eval/retrieval/README.md), pinned to A4.
- Next: collect and adjudicate Ahmad and Zain's binary judgments, freeze baseline metrics, update ADR-002, and add the quality gate.

## A6 — M7 Niche & Trend Analyst

- Requirements: M7-1..4
- Inputs: —
- Handoff: real niches/gaps for Z8
- Planned scope: M7 Niche & Trend Analyst: clustering, naming, monthly series, rising/flat/saturated, gaps with evidence, `/niches/match`, recompute CronJob

## A7 — M2 Profile/Session/Cache

- Requirements: M2-1..6, DATA-2/9, U1, U9
- Inputs: contracts `profile.py` (Ahmad)
- Handoff: real store for M3 (S4)
- Planned scope: M2 Profile/Session/Cache: `app` DB + Alembic, layered routes/services/repositories, users/profiles/ideas/versions/runs/verdicts/approvals/conversations, verdict cache API, compare
- Local acceptance and A8 interface handoff are in the [A7 spec](specs/A7-profile-session-cache.md).

## A8 — M1 Gateway

- Requirements: M1-2..5/7/8, API-P1..8, K8S-6
- Inputs: `FakeOrchestrator` until Z7
- Handoff: S4
- Local verification and cluster prerequisites: [A8 spec](specs/A8-gateway.md).
- Planned scope: M1 Gateway: register/login (argon2 + JWT), rate limits, validation, proxy to M2/M3, SSE from Redis Streams, `/metrics`, `/ops/summary`, HPA

## A9 — M1 UI (React + Vite + TS)

- Requirements: U1–U10 (UI side), M1-1/2/6, CI-3
- Inputs: SSE fixture until Z7
- Handoff: screenshots SS-8..15 and [A9 verification](specs/A9-ui.md)
- Planned scope: M1 UI (React + Vite + TS): login, profile, Discover, Validate chat + clarify, live agent feed + spend, approval prompt, verdict card (gates, six scores + evidence links, weights, confidence, stability, BORDERLINE flips), challenge, what-if → v2, history + compare, INSUFFICIENT EVIDENCE view, Ops dashboard; runtime `config.js`; component tests

## A10 — M14 delivery hardening

- Requirements: M14-1..5, JEN-1..4, K8S-1..12, DOCK-4
- Inputs: Z10 eval Job
- Handoff: SS-1..7 and [A10 acceptance](specs/A10-delivery-hardening.md)
- Planned scope: M14 delivery hardening: full Jenkinsfile (build+tag SHA, push, deploy, smoke, nightly eval), rollout + rollback demo, HPA demo, NetworkPolicy test evidence, requests/limits from `kubectl top`, green + failing runs, Trivy clean

## A11 — Report + submission (shared)

- Requirements: SUB-*
- Inputs: —
- Handoff: —
- Planned scope: Report + submission (shared)
- Evidence and open gates: [A11 submission evidence](specs/A11-submission-evidence.md)
