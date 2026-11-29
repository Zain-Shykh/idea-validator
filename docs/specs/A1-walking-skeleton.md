# A1 — Walking skeleton

| Field | Value |
|---|---|
| Owner | Ahmad |
| Author | Codex with Ahmad’s instructions |
| Branch | `feat/a1-walking-skeleton` |
| Status | In progress |
| Requirements | GEN-7/8, API-I7, DOCK-1–3, K8S-1/5, AVOID-8 |
| Architecture | §§7, 17, 19, 21 and D-016/D-017 |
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
