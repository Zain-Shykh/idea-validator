# A0 — Platform bootstrap

| Field | Value |
|---|---|
| Owner | Ahmad |
| Author | Codex with Ahmad’s instructions |
| Branch | `feat/a0-platform-bootstrap` |
| Status | In review (draft acceptance) |
| Requirements | M14-1–4, GIT-1, LOC-1–4, DOCK-3/4, CI-1–6, JEN-3/4, K8S-2/4/7/9 |
| Architecture | §16–19 |
| Depends on | Fresh `main` at `f5bf4dee2a0655f4f62cc313bda10084d4d02e08` |
| Issue / PR | #27 / #28 (draft) |

## Part A — Specification

### A1. Objective

Give both tracks reproducible PR checks and a shared platform foundation.

### A2. Context

Z1 supplied seven service workloads and Compose fragments, a namespace and a temporary dev overlay. Keep their DNS, ports, image conventions and contract behaviour.

### A3. Scope

A0 owns CI, shared Compose and Kubernetes resources, provisioning helpers and Jenkins bootstrap. A1 supplies the UI/gateway and other missing skeletons, A2 supplies Tools internet egress, A5 supplies retrieval tests, A9 supplies UI component tests, and A10 owns automated delivery and nightly evaluation.

### A4. Requirements and acceptance criteria

| Requirements | Acceptance | Proof |
|---|---|---|
| CI-1/2, M14-2 | Unprivileged PR runs the default suite, Ruff, mypy, registry and export gates | Local commands and Actions |
| CI-5/6, DOCK-3/4 | Tracked source images build and fail on CRITICAL vulnerabilities. A stable result covers every entry. Compose and dev manifests validate | Discovery fixture, workflow lint, Actions, rejected malformed manifest |
| GIT-1, M14-1 | Stable check names are documented and enforced on main | Admin confirmation of required checks |
| LOC-1/2, K8S-2/4 | Isolated Postgres/pgvector and Redis support the six integration tests. Dev overlay persists both stores and references scoped Secrets | Compose integration, Kustomize/schema checks, suitable Calico host smoke |
| K8S-7/9 | Namespace defaults to deny with DNS and internal exceptions. Ingress paths target A1 service names | Rendered rule inspection and live smoke after A1 |
| JEN-3/4, M14-3/4 | Jenkins image and polling skeleton agree with setup. GHCR helper previews SHA-tagged images and requires explicit push | Shell checks, dry run, Jenkins startup on delivery host |

### A5. Interfaces and contracts

Keep `postgres:5432`, `redis:6379`, existing host-port overrides, `db/POSTGRES_PASSWORD`, and `app-config` service URLs. Add Redis Secret wiring and keep external keys separate. Shared contracts are unchanged.

### A6. Design

Discover source images from Git's tracked paths. Validate manifest schemas from a pinned snapshot. Keep dev stores as single-replica Deployments with PVCs and `Recreate`. Give Jenkins read-only credential and tool checks plus the exact SHA-tag preview.

### A7. Failure handling

| Case | Expected behaviour |
|---|---|
| Missing image, failed build or CRITICAL finding | Aggregate image check fails |
| Wrong context, namespace label or missing required credentials | Secret helper exits prior to applying resources |
| Pre-A1 Ingress backends absent | Ingress schema still validates. Live route acceptance waits for A1. |

### A8. Test plan

Run the local Python baseline, the six disposable-store integration tests, strict schema checks, Actionlint, shell syntax and negative fixtures. Use the PR run for hosted image/Trivy evidence and a suitable Calico host for cluster evidence.

### A9. Assumptions and open questions

Use root build contexts for source images. The model-image Dockerfile requires an external GGUF and stays in Zain’s model release flow. Use a dedicated Minikube profile with Calico. On this 2-vCPU host, schema checks establish configuration evidence.

### A10. Risks

Cluster and admin acceptance require a delivery host and repository admin. Keep the draft status until those checks are evidenced. The shared overlay files and append-only documentation overlap with Zain’s open draft stack, so reconcile as described in Part C.

## Part B — Plan

### B1. Task breakdown

| Order | Task | Files | Verification |
|---|---|---|---|
| 1 | Set up stable PR checks and SHA-tagged tracked image discovery | `.github/workflows/pr-checks.yml`, `scripts/image_matrix.py` | Actionlint, discovery fixture, CI |
| 2 | Persist Compose and Kubernetes data stores, define policy and Ingress, and provision Secrets | `docker-compose.yml`, `k8s/`, `scripts/create_secrets.sh`, `.env.example` | Render plus strict schema, disposable store tests, destination refusal |
| 3 | Provide Jenkins image and polling skeleton and GHCR helper | `ci/jenkins/`, `Jenkinsfile`, `scripts/push_images.sh` | Shell syntax, dry run, handoff instructions |
| 4 | Separate acceptance test pass, fixes and documentation | This spec, plan, checklist, setup, decisions and AI usage | Compare to 1,801 passed, six deselected, record remaining evidence |

### B2. Commit plan

Commit the spec, ordered plan, CI, platform resources, delivery, fixes and evidence with conventional commits.

### B3. Definition of done

Complete the local proof and link the PR checks. Record runtime and admin-dependent criteria until demonstrated. Keep the PR draft while A0 acceptance blockers remain.

## Part C — Implementation and test report

### C1. Delivered

- `.github/workflows/pr-checks.yml`, `scripts/image_matrix.py`, and `scripts/validate_manifests.sh` run unprivileged PR checks with a stable aggregate image result.
- `docker-compose.yml` adds TCP readiness and Redis AOF storage. `k8s/overlays/dev/{postgres,redis}.yaml` adds the claims, pgvector and authenticated Redis. `k8s/base/{namespace,netpol-platform,ingress}.yaml` provides the shared platform. Orchestrator and Redis consume the same Secret.
- `scripts/create_secrets.sh` provisions credential groups in a checked destination. `ci/jenkins/Dockerfile`, `Jenkinsfile`, and `scripts/push_images.sh` supply polling, credential checks and SHA tagging. See setup §§5–6, 10, 12.

### C2. Deviations and fixes

D-026 records the dev PVC strategy, A1 Ingress dependency and initial CI scope. The independent reviewer identified that the packaging suite expects both stores in the dev overlay. Commit `0af9938` restored the paths and kept the PVC and credential changes. Secret input validation completes before invoking apply. The first hosted run reported deprecated Node 20 action metadata, so the final revision pins the supported Node 24 releases.

### C3. Test report

| Source | Command or fixture | Result |
|---|---|---|
| Local | `.venv/bin/python -m pytest -q` | 1,801 passed, six deselected, 274.11 s. Same count as the baseline. |
| Local | `.venv/bin/python -m pytest -q eval/behaviour/test_packaging.py` | 49 passed after the overlay path fix. |
| Local | `.venv/bin/python -m pytest -q -m integration` with only Postgres and Redis in isolated Compose, ports 15432/16379 | Six passed, 1,801 deselected, 36.90 s. The disposable project's resources were removed. |
| Local | `.venv/bin/python -m ruff check .`, `.venv/bin/python -m ruff format --check .`, `.venv/bin/python -m mypy libs services` | Lint clean, 259 files formatted, 118 source files type-checked. |
| Local | `.venv/bin/python scripts/check_registry.py`, `.venv/bin/python -m common.contracts.export --check` | 17 entries, schemas current. |
| Local | `docker compose config --quiet`, `KUBECONFORM=.venv/a0-tools/kubeconform scripts/validate_manifests.sh` | Pass. 39 valid, zero skipped. |
| Independent | `.venv/a0-tools/actionlint .github/workflows/pr-checks.yml`, `bash -n` each platform helper | Pass. Actionlint 1.7.11. |
| Independent | Same kubeconform 0.8.0 gate with a Service with string port on stdin | Exit 1, port must be integer. |
| Independent and local | `.venv/bin/python scripts/image_matrix.py --tsv` and isolated git fixture | Seven source images. A tracked evaluation Dockerfile is included with root context. The model artifact and untracked file are excluded. A missing tracked Dockerfile errors. The aggregate shell step exits 1 on failed or cancelled builds and failed discovery. |
| Independent | Mock kubectl and rendered NetworkPolicy selector/port checks | Wrong context, wrong namespace label and missing keys refused. Valid input used scoped server-side apply. No fixture secrets printed with shell tracing enabled. Policy edges match the intended DNS, ingress, backend and store paths. |
| Local | `docker build --check -f ci/jenkins/Dockerfile .`; `docker build -f ci/jenkins/Dockerfile -t idea-validator-jenkins:a0-verify .` | Pass. One-shot CLI smoke as Jenkins user verified Docker 29.5.1, Buildx and kubectl 1.37.2. |
| Local and independent | `scripts/push_images.sh --dry-run` | Seven GHCR tags with the checkout SHA. Mock Docker received no calls. Invalid owner rejected. |
| GitHub Actions | [Initial run](https://github.com/Zain-Shykh/idea-validator/actions/runs/46241717614) | Platform, discovery and all seven image builds and CRITICAL scans passed. The PR tracks the final action-pin rerun. |

### C4. Data-store runtime evidence

Disposable Postgres accepted `CREATE EXTENSION vector` and returned `[1,2]` from `SELECT '[1,2]'::vector` after restart. Authenticated Redis recovered a written key after restart. Ahmad runs the scoped rollout commands in setup §6 for Kubernetes PVC, Secret and readiness evidence. The project profile was absent here.

### C5. Handoff and follow-ups

- Zain can review the three stable checks in setup §12. The branch reports protected and the required-status API returns HTTP 403. A repository admin verifies the PR review rules and makes the checks required.
- When bringing A0 into #21/#23/#25, keep the dev resource entries and fold in Zain’s image revisions. Preserve `eval-job.yaml` and `drift-cronjob.yaml` beside the new base policy and Ingress lines. Preserve both additions to `.env.example`. The CI gate uses the existing `pyproject.toml`, which A0 leaves untouched. Z9’s Compose fragment changes are separate from A0’s root file change. Merge the shared docs additively and retain the distinct deviation IDs.
- A1 supplies the seven service manifests, Compose fragments and image pins, including `ui:8080` (frontend), `gateway:8000` (backend with `/api`), and internal APIs on 8000 under `tier=backend`. Use `libs/common` contracts and D-016/D-017 for run ownership and Profile readiness. Run S2 after A1 on the dedicated cluster.
- A2 supplies and proves Tools egress. A5/A9 supply retrieval and UI gates. A10 adds promotion, rollback, smoke and Z10 nightly comparison. Ahmad proves live Jenkins polling on the delivery host using the setup §10 container command, Secret file and initial pipeline run. GHCR publication requires an authorized operator.
