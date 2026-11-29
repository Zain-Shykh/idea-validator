# A0 — Platform bootstrap

| Field | Value |
|---|---|
| Owner | Ahmad |
| Author | Codex with Ahmad’s instructions |
| Branch | `feat/a0-platform-bootstrap` |
| Status | Draft spec |
| Requirements | M14-1–4, GIT-1, LOC-1–4, DOCK-3/4, CI-1–6, JEN-3/4, K8S-2/4/7/9 |
| Architecture | §16–19 |
| Depends on | Fresh `main` at `f5bf4dee2a0655f4f62cc313bda10084d4d02e08` |
| Issue / PR | Pending |

## Part A — Specification

### A1. Objective and context

Give both tracks reproducible PR checks and a shared platform foundation. Z1 supplied seven service workloads and Compose fragments, a namespace and a temporary dev overlay. Keep their DNS, ports, image conventions and contract behaviour.

### A2. Scope

A0 owns CI, shared Compose and Kubernetes resources, provisioning helpers and Jenkins bootstrap. A1 supplies the UI/gateway and other missing skeletons, A2 supplies Tools internet egress, A5 supplies retrieval tests, A9 supplies UI component tests, and A10 owns automated delivery and nightly evaluation.

### A3. Acceptance and test plan

| Requirements | Acceptance | Proof |
|---|---|---|
| CI-1/2, M14-2 | Unprivileged PR runs the default suite, Ruff, mypy, registry and export gates | Local commands and Actions |
| CI-5/6, DOCK-3/4 | Tracked source images build and fail on CRITICAL vulnerabilities. A stable result covers every entry. Compose and dev manifests validate | Discovery fixture, workflow lint, Actions, rejected malformed manifest |
| GIT-1, M14-1 | Stable check names are documented and enforced on main | Admin confirmation of required checks |
| LOC-1/2, K8S-2/4 | Isolated Postgres/pgvector and Redis support the six integration tests. Dev overlay persists both stores and references scoped Secrets | Compose integration, Kustomize/schema checks, suitable Calico host smoke |
| K8S-7/9 | Namespace defaults to deny with DNS and internal exceptions. Ingress paths target A1 service names | Rendered rule inspection and live smoke after A1 |
| JEN-3/4, M14-3/4 | Jenkins image and polling skeleton agree with setup. GHCR helper previews SHA-tagged images and requires explicit push | Shell checks, dry run, Jenkins startup on delivery host |

### A4. Interfaces and failure handling

Keep `postgres:5432`, `redis:6379`, existing host-port overrides, `db/POSTGRES_PASSWORD`, and `app-config` service URLs. Add Redis Secret wiring and keep external keys separate. Secret provisioning validates destination and required input before mutation. Matrix or discovery failure blocks the aggregate image check. No shared contract changes.

### A5. Assumptions and risks

Use root build contexts for source images. The model-image Dockerfile requires an external GGUF and stays in Zain’s model release flow. Use a dedicated Minikube profile with Calico. On this 2-vCPU host, schema checks establish configuration evidence. Admin settings and runtime cluster checks remain separate acceptance criteria.

## Part B — Plan

| Order | Task | Files | Verification |
|---|---|---|---|
| 1 | Set up stable PR checks and SHA-tagged tracked image discovery | `.github/workflows/pr-checks.yml`, `scripts/image_matrix.py` | Actionlint, discovery fixture, CI |
| 2 | Persist Compose and Kubernetes data stores, define policy and Ingress, and provision Secrets | `docker-compose.yml`, `k8s/`, `scripts/create_secrets.sh`, `.env.example` | Render plus strict schema, disposable store tests, destination refusal |
| 3 | Provide Jenkins image and polling skeleton and GHCR helper | `ci/jenkins/`, `Jenkinsfile`, `scripts/push_images.sh` | Shell syntax, dry run, handoff instructions |
| 4 | Separate acceptance test pass, fixes and documentation | This spec, plan, checklist, setup, decisions and AI usage | Compare to 1,801 passed, six deselected, record remaining evidence |

Commit in task order using conventional commits. Mark runtime and admin-dependent criteria pending until demonstrated. Open a draft PR if any acceptance blocker remains.
