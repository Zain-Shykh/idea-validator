# A9 authenticated UI

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a9-ui` |
| Base | A8 PR #42, including its owned citation resolver |
| Requirements | U1–U10 UI, M1-1/2/6, CI-3 |
| Review | Separate draft stacked on A8 |

## Implementation and acceptance

| Requirement | UI behavior | Verification |
|---|---|---|
| U1 | Register and sign in, then load and update a versioned student profile. A protected 401 clears the browser session. | Component test sends authorization and editable profile fields only. |
| U2 | Discover by niche and result count. Show ranked verdicts with the run's reason and resolve idea titles from Gateway history. | Component test starts Discover and checks title and reason. |
| U3–U5 | Validate an idea, watch the running agent, tool calls and spend, approve or decline a quoted search, and answer pending clarifications. The live feed reconnects from its last received SSE ID. | Component test exercises authenticated Validate, stream reconnect, approval and clarification. The API test decodes an event split across UTF-8 and frame boundaries. |
| U6/U10 | Show verdict, confidence, stability, gates, weights, all six dimensions and score rationales. Resolve cited quotes and source URLs through the owned verdict's A8 evidence route. Show missing evidence and retain abstentions without inventing scores. | Component tests use exported M11 verdict fixtures, check six rows, citations, borderline sensitivity and missing evidence. |
| U7/U8 | Challenge a cited claim, show the critic's result, and offer applicable concrete what-if proposals. Applying a proposal opens the returned version's workflow run. | Component test verifies exact challenge and apply bodies and returned run. |
| U9 | Filter history, inspect versions, and compare two distinct ideas on their six dimensions. | Component test covers version selection and comparison. |
| AO-6 | Display authenticated AgentOps counts, spend, latency, approvals and cache rate. | Component test checks totals and latency table. |
| M1-1/2/6, CI-3 | React, TypeScript and Vite use the same-origin runtime `config.js`. Explicit demo mode retains A1. Shared Pydantic exports generate TypeScript contracts and CI checks for drift, lint, types, component tests and production build. | Vitest and React Testing Library, Compose A1 smoke, and A9 overlay schema validation. |

The A9 deployment overlay inherits A8 and A7. The browser calls Gateway only.
PostgreSQL, Redis, runtime policy enforcement, TLS Ingress and actual HPA
behavior retain their A7/A8 live acceptance gates.

## Cluster attempt

The isolated `idea-validator-a79-live` profile had a private kubeconfig.
The documented start request exited with `RSRC_INSUFFICIENT_CORES` because
the executor has two CPUs. A retry at two CPUs, 3500 MB RAM and a 3 GB
requested disk created a node and exited with `RSRC_DOCKER_STORAGE` when
Docker's backing filesystem reached 100% with 28 MB available. No
Kubernetes API or Calico enforcement check occurred. The disposable profile
was deleted and the seeded data volumes were preserved. A7 migration,
trusted-backend readiness, frontend denial, Ingress isolation and restart
proof remain pending. A8 TLS, account isolation, SSE replay and HPA scaling
remain pending behind those checks.

## Executed checks

| Command | Observed result |
|---|---|
| `minikube start -p idea-validator-a79-live --driver=docker --container-runtime=containerd --kubernetes-version=v1.37.0 --cni=calico --cpus=6 --memory=7g --disk-size=30g` | `RSRC_INSUFFICIENT_CORES`. |
| Same start command with `--cpus=2 --memory=3500mb --disk-size=3g` | `RSRC_DOCKER_STORAGE`; backing filesystem 100% full. |
| `npm --prefix services/ui run contracts:check`, `npm --prefix services/ui run lint`, `npm --prefix services/ui run typecheck`, `npm --prefix services/ui test`, `npm --prefix services/ui run build` | All passed. Vitest ran nine tests across two files. |
| `docker build --network=host -f services/ui/Dockerfile -t idea-validator-ui:a9-verify .` | Built the source image with passing lint, Vitest, type checking and Vite build. |
| `A1_SMOKE_IMAGE_TAG=a9-verify scripts/smoke_a1.sh` | UI proxy returned 202, owned run 200, foreign run 404 and a six-dimension `INSUFFICIENT_EVIDENCE` verdict. |
| `KUBECONFORM=/tmp/kubeconform scripts/validate_manifests.sh` | 243 valid, zero invalid, errors or skipped. |
| `.venv/bin/python -m pytest -q services/gateway/tests` | 21 passed, two deselected. The targeted real-store integration separately passed both tests. |

The built UI was opened in headless Chromium with deterministic Gateway
responses. Sign-in/profile and ranked Discover had no page errors. See
[SS-8](../evidence/screenshots/SS-8-a9-profile.png) and
[SS-9](../evidence/screenshots/SS-9-a9-discover.png).
