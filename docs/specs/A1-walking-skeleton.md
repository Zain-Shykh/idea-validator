# A1 — Walking skeleton

| Field | Value |
|---|---|
| Owner | Ahmad |
| Author | Codex with Ahmad’s instructions |
| Branch | `feat/a1-walking-skeleton` |
| Status | In review, draft pending live S2 |
| Requirements | GEN-7/8, API-I7, DOCK-1–3, K8S-1/5, AVOID-8 |
| Architecture | §§7, 17, 19, 21 and D-016/D-017 |
| Issue / PR | #29 / #30 |
| Depends on | Z0 contracts, Z1–Z8 on main, open A0 #28 at `6bc56d4563ac736c10d6116b8aee83d5da7861d1` |

## Part A — Specification

### A1. Objective

Make Ahmad’s seven services deployable and demonstrate a Validate run from the packaged UI through the real gateway, orchestrator and verdict engine.

### A2. Context

The orchestrator now runs the Z7/Z8 state machine. Its Z1 stub was replaced. Use the current empty-evidence and abstention path, with typed A1 Profile, KB and Scouts fixtures and the real Critic rail and approval policy. Verify the downstream calls in isolated Compose.

### A3. Scope

Seven entry points, probes, dev fixtures and package wiring. The browser submits and displays one Validate run. Discovery, production auth and profile persistence, internet access, indexing, live scouting, analytics and the full UI belong to A2–A9.

### A4. Acceptance criteria

| ID | Requirements | Acceptance and proof |
|---|---|---|
| A1-1 | GEN-7/8, API-I7 | Six Python APIs reuse common bootstrap. Focused tests cover typed fixtures, 422 envelopes, readiness, and unsupported operations. UI image exposes both probes. |
| A1-2 | AVOID-8, D-016 | The same-origin browser API keeps /api intact. The gateway issues a signed dev session, drops inbound identity, and uses that user for M2 and M3. Unit tests exercise spoofed headers, session isolation and peer failure. |
| A1-3 | AVOID-8 | Isolated Compose smoke submits through the built UI, polls the real M3, validates M11’s card with the exported schema, and checks run-correlated downstream evidence. |
| A1-4 | DOCK-1–3, K8S-1/5, D-017 | Root discovery sees the seven additional images. Strict rendering verifies names, probes, tier labels and pins. Compose schema and hosted build/scan pass. Dev Kustomize requires Profile plus Verdict readiness. |
| A1-5 | S2 | A suitable Calico host proves 14 service workloads, Ingress and the live run/card path. Record the exact handoff if the host is absent. |

### A5. Interfaces

Use Z0 gateway, profile, scouts, tools, KB, analyst and orchestrator contracts. The gateway exposes Validate, status and approval for the fixture flow. The Profile fixture stores only ephemeral ideas, runs, approvals and verdicts, with cache misses. Passive search and analytics return empty results. Tools accepts typed requests and returns a stub error without external calls.

### A6. Design

Use one replica for the in-memory Profile and signed demo session issuer. Keep both disabled unless opted in by deployment configuration. Load the UI API prefix at container startup, keep it same-origin, and route /api unchanged. Keep A1 dev pins in a Kustomize component so Zain’s pinned image list remains compatible.

### A7. Edge cases

Missing/invalid sessions and mismatched run owners return 404. Failed peers return a controlled error. The smoke has a deadline and proves the downstream calls. Local stores and credentials are disposable.

### A8. Test plan

Run focused service/packaging checks, UI tests/types/build, the full Python baseline and the A0 gates. Compare hosted CI and local integration evidence separately.

### A9. Assumptions

The dedicated dev deployment opts into unauthenticated demo sessions. Sessions and state reset on restart. A2–A9 provide production behavior.

### A10. Risks

The Codespace has two CPUs and no project Minikube profile. Full S2 requires the dedicated host, Secrets and available workload/model images.

## Part B — Plan

| Order | Work | Verification |
|---|---|---|
| 1 | Implement and test the five internal API fixtures and the gateway | Focused probe, contract and ownership tests |
| 2 | Build the React/Vite/TypeScript demo and runtime proxy | UI tests, type check, build and image HTTP |
| 3 | Register Compose, manifests and SHA pins | Strict schema, discovery and packaging tests |
| 4 | Run the isolated smoke and a separate review, then fix and rerun | Real hops, schema-valid card and negative tests |
| 5 | Record evidence and open a stacked PR | CI and remaining S2 handoff |

Commit each slice conventionally. Update the checklist, plan, deviations and AI log after verification. A1 is accepted when the criteria above are evidenced and reviewed.

## Part C — Implementation and test report

### C1. Shipped interfaces

All service images serve `GET /health` and `GET /ready`. Compose publishes the documented loopback ports. Kubernetes uses the ports and tiers expected by the A0 policies.

| Service | A1 behavior | Image port |
|---|---|---|
| UI | React Validate form, run status, optional decline, and returned Verdict card. Nginx serves runtime `/config.js` and keeps `/api` intact. | 8080 |
| Gateway | Typed `POST /api/validate`, `GET /api/runs/{id}` and `POST /api/runs/{id}/approve`. Signed synthetic identity, actual M2/M3 forwarding. Public probe aliases under `/api`. | 8000 |
| Profile | Typed fixture profile, create/read idea and version, create/read/patch run and approval, store/read Verdict and cache-miss/no-op. Auth, compare, update-profile and new versions return typed-request 501. | 8000 |
| Scouts | `POST /scout` returns no fetched pages or card IDs. | 8000 |
| Tools | `POST /fetch` and `POST /llm/chat` enforce the Z0 input and return 501 `A1_STUB`. | 8000 |
| KB | `POST /search` returns the empty fixture index, evidence IDs are missing, cards return 404, stats are empty, ingestion returns 501. | 8000 |
| Analyst | `GET /niches`, `POST /niches/match`, `GET /niches/{id}/series`, `GET /gaps` return empty typed sets. | 8000 |

### C2. Deviations and findings

D-027 records the supported fail-safe path through the current M3/M11 and the fixture identity boundary. The separate review exercised forged headers, two distinct synthetic users, HMAC tampering, the rendered policy selectors and a wrong-run trace. It found that the UI startup guard needed a character check before its line-oriented path check. The fix rejects multiline input before writing runtime JavaScript. The initial hosted run found five CRITICAL findings in the UI runtime packages. A1 moved to the pinned Nginx 1.30.8 Alpine image with patched Brotli and retained UID/GID 101.

### C3. Verification

| Source | Command or check | Result |
|---|---|---|
| Local | `.venv/bin/python -m pytest -q services/gateway/tests eval/behaviour/test_packaging.py` | 70 passed, including both A1 test modules and the existing Zain packaging suite. |
| Local | `.venv/bin/python -m pytest -q` | 1,822 passed, zero failed/skipped, six deselected, 229.36 s. A0 had 1,801 passed and six deselected. |
| Local | `.venv/bin/python -m ruff check .`, `.venv/bin/python -m ruff format --check .`, `.venv/bin/python -m mypy libs services` | All passed, 269 formatted files and 124 typed source files. |
| Local | `.venv/bin/python scripts/check_registry.py`, `.venv/bin/python -m common.contracts.export --check` | 17 entries, schemas current. |
| Local | `npm --prefix services/ui test`, `npm --prefix services/ui run typecheck`, `npm --prefix services/ui run build` | Three tests passed, typecheck and Vite build passed. |
| Local and independent | Quiet root and smoke Compose configuration, `KUBECONFORM=.venv/a0-tools/kubeconform scripts/validate_manifests.sh`, `.venv/bin/python scripts/image_matrix.py --tsv` | Both configs valid. Strict kubeconform accepted 53 resources, zero invalid/errors/skipped. Fourteen source images discovered. |
| Local Compose | `A1_SMOKE_IMAGE_TAG=a1-local-smoke-v2 scripts/smoke_a1.sh` | Nine services healthy. Real packaged UI HTTP and downstream evidence below. |
| Hosted | [Initial A1 run](https://github.com/Zain-Shykh/idea-validator/actions/runs/46244124346) | 16 of 18 jobs passed, including 1,822 Python tests. The UI image scan and its required aggregate failed on the original runtime image. See PR #30 for the patched revision run. |
| Cluster | `minikube -p idea-validator status` | Project profile absent, exit 85. Live S2 is pending. |

### C4. Compose smoke evidence

The standard Docker build hit PyPI read timeouts inside this Codespace. The
UI was built with its tracked Dockerfile. Verification copies of the seven
Python Dockerfiles installed the same pinned service requirements from an
isolated wheelhouse populated by host Python. The source, base images, build
context and entry points matched the tracked recipes. The tracked recipes
are used in CI.

Project `idea-validator-a1-99ae569283` ran UI, gateway, Profile, KB, Scouts,
Critic, Orchestrator, Verdict and Redis, with one ephemeral loopback UI port.
The HTTP driver fetched the built HTML, asset and runtime config, then sent
`POST /api/validate` through that UI's Nginx without rewriting `/api`. It
received 202, then 200 from the owned status endpoint and 404 from a separate
client presenting a forged identity header. Run
`run_01M8K7ZHQT2BPPSBHDX0A3P550` completed with
`INSUFFICIENT_EVIDENCE` and six dimensions. The raw card passed the exported
`core.Verdict.json` schema and the Pydantic model. M3 and M11 access logs
showed `POST /runs` 202 and `POST /verdict` 200. The same run's trace recorded
successful `input_rail`, `search_kb` and uncached `final_verdict`. This is
HTTP verification of the built image. React client behavior also has
separate unit tests. The disposable stack and Redis volume were removed.

### C5. Handoff

- A1 is stacked on open A0 #28 at `6bc56d4`. Zain's source files and shared contracts were preserved. Reconcile additive edits to `pyproject.toml`, `.env.example`, Kustomize resources and phase docs with Z9–Z11. Keep the A1 dev component alongside Zain's image pins.
- Ahmad or Zain runs the S2 instructions in `docs/setup.md` §6 on the dedicated Calico host. Full proof needs all fourteen workload images, the scorer model/import Job, the A0 stores, PVCs and Secrets, and a working Ingress address. Record live results separately from the Compose and CI checks.
- A2 replaces the typed 501 handlers in `services/tools/src/tools/main.py` with the real adapter behind `TOOLS_URL`. Reuse `libs/common/src/common/contracts/tools.py`, `common.llm`, and the `tools:8000` Service. Bind the existing `api-keys` Secret to Tools only. Add the scoped Tools egress allowance and live policy proof in A2. A3/A4 then provide connector and corpus inputs.
