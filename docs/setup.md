# Setup Guide

> How to set up the project on a new machine (for Ahmad, markers, or anyone cloning the repo). Commands are for **Ubuntu 24.04**; macOS/Windows (WSL2) work with the equivalent installers.
> Some steps only become runnable after the phase that creates the files (marked *after A0*, *after Z1*, …). Running the finished system end to end is summarised in the root `README.md`.

## Contents
1. [Prerequisites](#1-prerequisites)
2. [Clone and git](#2-clone-and-git)
3. [Python virtual environment](#3-python-virtual-environment)
4. [Environment variables and keys](#4-environment-variables-and-keys)
5. [Local development with Docker Compose](#5-local-development-with-docker-compose)
6. [Kubernetes (minikube + Calico)](#6-kubernetes-minikube--calico)
7. [Local LLM (Ollama)](#7-local-llm-ollama)
8. [Cleanup, teardown and disk space](#8-cleanup-teardown-and-disk-space)
9. [Claude Code (optional)](#9-claude-code-optional)
10. [Jenkins and GHCR](#10-jenkins-and-ghcr)
11. [Fine-tuning environment (Colab/Kaggle)](#11-fine-tuning-environment-colabkaggle)
12. [Verify your setup and PR checks](#12-verify-your-setup-and-pr-checks)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. Prerequisites

Versions tested on the reference machine (Ubuntu 24.04, 8 CPU, 15 GB RAM). Newer patch versions are fine.

| Tool | Tested version | Needed for | Install |
|------|----------------|-----------|---------|
| git | 2.43 | everything | `sudo apt install git` |
| GitHub CLI `gh` | 2.101 | PRs, issues, branch protection | https://cli.github.com → `gh auth login` |
| Python | 3.12.3 | services, jobs, tests | `sudo apt install python3.12 python3.12-venv` |
| Node.js + npm | 24.17 | UI (React + Vite) | https://nodejs.org (or `nvm install 24`) |
| Docker Engine + Compose | 29.8 / v5.5 | images, local dev | https://docs.docker.com/engine/install/ubuntu/ ; add yourself to the `docker` group |
| kubectl | 1.37 | Kubernetes | https://kubernetes.io/docs/tasks/tools/ |
| minikube | 1.39 | local cluster | https://minikube.sigs.k8s.io/docs/start/ |
| kubeconform | 0.8 | manifest validation | `go install github.com/yannh/kubeconform/cmd/kubeconform@latest` or release binary |
| Ollama | 0.40 | free local LLM for dev | https://ollama.com/download |
| Trivy (optional) | latest | local image scan (CI does it anyway) | https://trivy.dev |

**Hardware/disk:** ≥ 8 GB RAM free for the cluster, **≥ 20 GB free disk** recommended (venv ≈ 1 GB, minikube node + images ≈ 8–10 GB, model ≈ 1 GB). No GPU needed locally (fine-tuning runs on Colab/Kaggle).

**Accounts / keys:** GitHub account (collaborator on the repo), **Google AI Studio API key** for Gemini (free tier: https://aistudio.google.com/apikey), **GitHub personal access token** (fine-grained, public repo read-only — for the GitHub scout's higher rate limit). Optional: Product Hunt developer token, Reddit app credentials.

## 2. Clone and git

```bash
gh auth login                                   # HTTPS, browser login
gh repo clone Zain-Shykh/idea-validator
cd idea-validator
git config user.name  "Your Name"
git config user.email "you@example.com"         # the email linked to your GitHub account (contribution table must match)
```
`main` is protected: work on branches and open PRs (see `docs/workflow.md` §3).

## 3. Python virtual environment

One repo-wide virtualenv for local tooling and tests (each service image has its own pinned `requirements.txt`). Deleting `.venv` frees ~1 GB when the project is over.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e libs/common                      # shared contracts package
# only for LLM_BACKEND=direct: pip install -e 'libs/common[direct]' (already in requirements-dev.txt)
```
Each new terminal: `source .venv/bin/activate`. VS Code: select `.venv/bin/python` as interpreter.

Install the A1 UI with `npm --prefix services/ui ci`, then run `npm --prefix services/ui test`, `npm --prefix services/ui run typecheck` and `npm --prefix services/ui run build`.

## 4. Environment variables and keys

```bash
cp .env.example .env        # .env is git-ignored — never commit it
# edit .env: GEMINI_API_KEY, GITHUB_TOKEN, passwords, JWT secret
```
- Generate secrets: `python -c "import secrets; print(secrets.token_urlsafe(32))"` for `JWT_SECRET`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`.
- Section 6 provisions Kubernetes Secrets from `.env`. Use nonempty `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, and `JWT_SECRET`. Optional provider keys go only into the `api-keys` Secret.

## 5. Local development with Docker Compose

The root Compose file owns PostgreSQL 16 with pgvector and Redis 7. Services use
`postgres:5432` and `redis:6379` inside Compose. Local ports bind to loopback and
can be overridden by `POSTGRES_HOST_PORT` and `REDIS_HOST_PORT`. Both stores
have health checks and named volumes. Redis uses AOF persistence. Postgres makes
the vector extension available, and A4 enables it through the KB migrations.

```bash
docker compose config --quiet
docker compose up -d --wait postgres redis
docker compose ps
docker compose down                            # preserves volumes
```

Use `docker compose up --build` for the service stack when its dependencies are
available. See §7 for working paths and architecture §19 for host ports. Compose
is for local development.

Evaluation, tuning, replay and drift commands (and their env vars): [`jobs/evaluation/README.md`](../jobs/evaluation/README.md). On the cluster, `scripts/check_eval.sh` needs the Secret `db`, the evaluation image and `eval/results/baseline.json`.

Load and resource sizing (K8S-5): `scripts/load_validate.py` (needs `ORCHESTRATOR_URL`, `PROFILE_URL`, `AGENTOPS_URL`) wrapped by `scripts/sample_resources.py` (`KUBE_CONTEXT`, `NAMESPACE`). Commands and the cold-cache step for model servers: [`evidence/resources.md`](evidence/resources.md). `scripts/standins/` replaces M2, M5 and M6 for cluster checks only; its numbers are no result.

### A1 Validate demo

Run from the repository root with the Python 3.12 development environment.

```bash
scripts/smoke_a1.sh
```

The script creates a new Compose project, publishes only the built UI on a
random loopback port, and starts the UI, gateway, Profile, KB, Scouts, Critic,
Orchestrator, Verdict and Redis. It requests the built HTML, asset and runtime
`config.js`, then sends the Validate request through the UI's same-origin
`/api` proxy. The smoke checks HTTP 202, owned status HTTP 200 and an anonymous
spoofed status request returning 404. It validates the returned card against
`libs/common/schemas/core.Verdict.json` and checks the real downstream access
logs and run-correlated M3 traces. The script removes its disposable project
and volumes on exit.

The default command builds from the tracked Dockerfiles. If those image tags
have already been built locally, set `A1_SMOKE_IMAGE_TAG` to their common tag
to reuse them without rebuilding. Keep all eight source images on that tag.
The default Dev Compose UI is at `http://127.0.0.1:5173/` when started for
manual use. The Vite development server also uses that port and proxies
`/api` to the local gateway at :8001.

The A1 Compose override and dev Kubernetes fixture opt into `GATEWAY_DEMO_MODE`
and `PROFILE_DEMO_MODE`. The images default to disabled. The fixture stores
ideas, approvals, run checkpoints and verdicts in memory. Gateway sessions
use signed HttpOnly same-site cookies with a key held by the gateway process.
Both services run one replica and reset on restart. Keep this fixture on a
dedicated development host. A7 provides durable storage, A8 owns public
authentication and A9 supplies the full UI.

### A7 real Profile

Run the Profile slice with `docker compose up -d --build --wait profile`.
Compose starts PostgreSQL and Redis, runs the Alembic migration in
`profile-migrate`, and then starts Profile on loopback port 8002.
Use the existing `POSTGRES_*` and `REDIS_PASSWORD` settings, and optionally
`APP_DB` (default `app`). `PROFILE_CACHE_TTL_S` defaults to 604800 seconds.
`/ready` checks the Profile migration and authenticated Redis access.

Use a disposable Compose project for tests. The following assumes the default
Profile loopback port is free. Keep this environment file local.

```bash
a7_env=$(mktemp)
chmod 600 "$a7_env"
cat > "$a7_env" <<EOF
APP_DB=a7_profile_test
POSTGRES_HOST_PORT=55488
REDIS_HOST_PORT=56388
POSTGRES_PASSWORD=$(openssl rand -hex 24)
REDIS_PASSWORD=$(openssl rand -hex 24)
EOF
docker compose --env-file "$a7_env" -p idea-validator-a7-test up -d --build --wait profile
set -a
source "$a7_env"
set +a
A7_TEST_DATABASE_URL="postgresql+psycopg://ideaval:${POSTGRES_PASSWORD}@127.0.0.1:${POSTGRES_HOST_PORT}/${APP_DB}" \
A7_TEST_REDIS_URL="redis://:${REDIS_PASSWORD}@127.0.0.1:${REDIS_HOST_PORT}/0" \
A7_TEST_PROFILE_URL=http://127.0.0.1:8002 \
A7_TEST_PROFILE_CONTAINER=idea-validator-a7-test-profile-1 \
.venv/bin/python -m pytest -q -m integration services/profile/tests
docker compose --env-file "$a7_env" -p idea-validator-a7-test down --volumes
rm "$a7_env"
unset POSTGRES_PASSWORD REDIS_PASSWORD
```

The test suite requires a PostgreSQL database ending in `_test` and the project
pgvector image. Omitting the Profile URL runs equivalent ASGI app instances
against the supplied stores. The URL enables actual HTTP and container restarts.

On the dedicated Calico development host, build `idea-validator-profile:a7-local`
from `services/profile/Dockerfile`, load it into the cluster's node runtime,
and apply `k8s/overlays/a7`. Create the existing `db` and `redis` Secrets
as in §6 before starting Profile. The A7 overlay selects the real Profile
and disables Gateway's signed fixture session. Use the internal service from
a trusted backend until A8 supplies public auth. The existing dev overlay
still selects the A1 fixture.

### A8 real Gateway

Use the A7 Profile with Gateway, Orchestrator, AgentOps and Redis. Set
`JWT_SECRET` to a random secret of at least 32 bytes and keep it stable across
Gateway replicas. Gateway reads signed bearer tokens on protected `/api`
routes, including SSE. `JWT_EXPIRE_MINUTES` defaults to 60.

For local integration, point `A8_TEST_DATABASE_URL` at a disposable
`a8_*_test` PostgreSQL database and `A8_TEST_REDIS_URL` at a disposable Redis.
Run `.venv/bin/python -m pytest -q -m integration services/gateway/tests/integration`.
These tests mount the actual Profile and Orchestrator apps and use deterministic
downstream model fixtures. The Redis rate counters and event streams are real.

For the Calico acceptance run, load locally built
`idea-validator-gateway:a8-local` and `idea-validator-profile:a7-local` images
into the cluster node runtime and apply `k8s/overlays/a8` after creating the dev
Secrets. Enable the cluster metrics server for the Gateway HPA. Set
`FORWARDED_ALLOW_IPS` in the app ConfigMap or Compose environment to the actual
trusted Ingress or UI proxy IPs/CIDRs. Untrusted forwarding headers are ignored.
Without trusted proxy configuration, client requests use the direct peer address
for the authentication limit. Use TLS for the public ingress.

### A9 authenticated UI

Start the UI with the real A8 Gateway and retain a same-origin API prefix.
The built UI reads `UI_API_BASE_URL` from `/config.js` at runtime. An explicit
`UI_DEMO_MODE=true` selects the A1 demo, as the A1 smoke override does.

Use Node 24 from the repo root. The UI CI checks run

```bash
npm --prefix services/ui ci --no-fund
npm --prefix services/ui run contracts:check
npm --prefix services/ui run lint
npm --prefix services/ui run typecheck
npm --prefix services/ui test
npm --prefix services/ui run build
```

After changing a public Pydantic contract, export the common JSON schemas and
run `npm --prefix services/ui run contracts`. For a cluster UI deployment,
load `idea-validator-ui:a9-local` and apply `k8s/overlays/a9` on the dedicated
host after A7 and A8 cluster acceptance. The UI resolves verdict source links
through A8's owner-checked evidence endpoint.

### Isolated integration tests

AgentOps creates and drops the database named by `AGENTOPS_TEST_DATABASE_URL`.
Use a disposable project, free host ports and a name ending in `_test`. The
orchestrator fixture uses `REDIS_HOST_PORT` and `REDIS_PASSWORD` from the same
shell. The example creates credentials in memory and removes only the volumes
allocated to its randomly named project.

```bash
(
  set +x
  set -euo pipefail
  project="idea-validator-it-$(openssl rand -hex 5)"
  export POSTGRES_USER=ideaval POSTGRES_HOST_PORT=15432 REDIS_HOST_PORT=16379
  export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
  export REDIS_PASSWORD="$(openssl rand -hex 24)"
  export AGENTOPS_TEST_DATABASE_URL="postgresql+psycopg://ideaval:${POSTGRES_PASSWORD}@127.0.0.1:${POSTGRES_HOST_PORT}/ops_test"
  compose=(docker compose --env-file /dev/null -p "$project")
  trap '"${compose[@]}" down --volumes' EXIT
  "${compose[@]}" up -d --wait --wait-timeout 90 postgres redis
  .venv/bin/python -m pytest -q -m integration
)
```

## 6. Kubernetes (minikube + Calico)

Use a dedicated profile on a host with adequate CPU, RAM and disk (see §1).
Calico enforces the namespace NetworkPolicies. The Ingress and metrics-server
addons enable the route and resource measurements.

```bash
minikube start -p idea-validator --driver=docker --container-runtime=containerd \
  --kubernetes-version=v1.37.0 --cni=calico --cpus=6 --memory=7g --disk-size=30g
minikube -p idea-validator addons enable ingress
minikube -p idea-validator addons enable metrics-server
kubectl config use-context idea-validator
```

Confirm the context, then create the labeled namespace and provision credentials.

```bash
test "$(kubectl config current-context)" = idea-validator &&
  kubectl --context idea-validator apply -f k8s/base/namespace.yaml &&
  scripts/create_secrets.sh idea-validator .env
```

The helper requires the named current context and the labeled namespace. It
applies the `db`, `redis`, `jwt` and `api-keys` Secrets without printing their
contents. Kubernetes consumers load passwords as environment variables. Plan
credential rotation separately for existing database volumes and restart
affected consumers when updating environment-backed Secrets.

```bash
scripts/validate_manifests.sh
test "$(kubectl config current-context)" = idea-validator &&
  kubectl --context idea-validator apply -k k8s/overlays/dev
kubectl --context idea-validator -n idea-validator get pods,pvc,ingress,networkpolicy
kubectl --context idea-validator -n idea-validator rollout status deployment/postgres --timeout=120s
kubectl --context idea-validator -n idea-validator rollout status deployment/redis --timeout=120s
```

The dev overlay uses single-replica Deployments with retained PVCs and
`Recreate` updates. If migrating an old Z1 profile, take a backup of any
Postgres data you want to keep before applying the new workload. Its original
`emptyDir` is replaced by a fresh 5 GiB claim. Redis uses a 1 GiB claim.

Source images use `ghcr.io/zain-shykh/idea-validator-<name>:<sha7>`.
Use `scripts/push_images.sh --dry-run` for exact tags. Select those tags in
the dev overlay after publication or build and load matching images into the
dedicated profile. The scorer import Job also needs
`ghcr.io/zain-shykh/idea-validator-scorer-model:base-v1`.
Follow [the model-image setup](../jobs/finetune/model-image/README.md) if a
local model image is needed.

### S2 Ingress and all-service smoke

The A0 Ingress for `idea-validator.local` sends `/` to `ui:8080`
(`app=ui,tier=frontend`) and the intact `/api` prefix to `gateway:8000`
(`app=gateway,tier=backend`). Other internal services use port 8000 and
`tier=backend`. The dev component enables the fixtures, pins the seven A1
images, and sets M3 readiness to `profile,verdict` per D-017.

Ahmad or Zain should run S2 on the dedicated Calico host. Complete the context
and namespace checks, provision `db`, `redis`, `jwt` and `api-keys`, and
make the rendered images available to the node. Use the seven Zain image
revisions in `k8s/overlays/dev/kustomization.yaml`, the seven A1 source
revisions in `k8s/overlays/dev/a1/kustomization.yaml`, and the pinned
data-store, llama.cpp and scorer-model images. The scorer needs its
`model-import` Job to complete before it is Ready. Build and load missing
source images at the corresponding source revision. A0/A1 leave publisher
and model release actions to the owners.

```bash
test "$(kubectl config current-context)" = idea-validator &&
  kubectl --context idea-validator get namespace idea-validator &&
  kubectl --context idea-validator apply -k k8s/overlays/dev
kubectl --context idea-validator -n idea-validator wait --for=condition=complete job/model-import --timeout=300s
kubectl --context idea-validator -n idea-validator wait --for=condition=Available deployment --all --timeout=300s
kubectl --context idea-validator -n idea-validator get pods,pvc,ingress,networkpolicy
curl --fail --resolve "idea-validator.local:80:$(minikube -p idea-validator ip)" http://idea-validator.local/api/health
```

Map `idea-validator.local` to the project Minikube IP on the test host, open
the UI for a browser smoke, and verify the contract and service hops through
the Ingress with the same driver used by Compose.

```bash
result=$(.venv/bin/python scripts/smoke_a1.py http http://idea-validator.local)
printf '%s\n' "$result"
run_id=$(printf '%s' "$result" | .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["run_id"])')
{
  kubectl --context idea-validator -n idea-validator logs deployment/orchestrator
  kubectl --context idea-validator -n idea-validator logs -l app=verdict --tail=-1
} | .venv/bin/python scripts/smoke_a1.py trace "$run_id"
```

A2/A10 demonstrate egress enforcement with the real Tools path. See
`docs/work-distribution.md` §5 for the complete S2 acceptance criteria.

## 7. Local LLM (Ollama)

### A2 Tools gateway

The server reads `config/sources.yaml`, `config/llm-models.yaml` and
`config/budgets.yaml`. Compose mounts them at `/etc/tools` and listens at
`127.0.0.1:8005`. The Kubernetes Tools pod gets the same files from its
ConfigMap and only `GEMINI_API_KEY` from the existing `api-keys` Secret.
Fetch remains available when that key is absent. The provider route returns
`503 PROVIDER_UNCONFIGURED`.

Put the key in your ignored local `.env` when you have permission to use the
provider, then start only Tools. Use these variables with the existing
caller start command. Containers use `http://tools:8000`.

```bash
docker compose up -d --build tools
export LLM_BACKEND=gateway
export TOOLS_URL=http://127.0.0.1:8005
```

For one authorized live Gemini check, run this against the local Tools
service. The server injects credentials and the command prints only usage
and accounting fields.

```bash
curl --fail-with-body --max-time 55 -sS "$TOOLS_URL/llm/chat" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: a2-live-once' \
  --data '{"run_id":"run_a2_live","agent":"smoke","model_alias":"agent-cheap","messages":[{"role":"user","content":"Reply with OK only."}],"max_tokens":64}' |
  .venv/bin/python -c 'import json,sys; d=json.load(sys.stdin); print({k:d[k] for k in ("model","tokens_in","tokens_out","cost_usd","cache_hit")})'
```

Expected HTTP 200 with measured tokens, known positive USD cost and
`cache_hit: false`. Use a fresh run identifier for a distinct authorized
check. Use the ASGI tests in `services/tools/tests/test_tools_a2.py` for
repeatable no-cost verification.

### A2 source integration for A3

Call internal `POST /fetch` with `url`, `connector`, `run_id`,
`mode: "json"` (or `"text"`) and an explicit `max_bytes`. Use a stable run
ID when fetching multiple pages. Store the requested source URL and the
resolved `Content-Location` in the connector's provenance. `content` is
UTF-8 text or a JSON string to parse separately. Preserve `fetched_at` and
`injection_flags`. Treat any remaining remote text strictly as data.

| Connector | Public HTTPS routes | Policy |
|---|---|---|
| `hackernews` | `hacker-news.firebaseio.com/v0/{item/<id>,topstories,newstories,beststories,askstories,showstories,jobstories,maxitem}.json`; `hn.algolia.com/api/v1/{search,search_by_date,items/<id>}` | 30 requests/min per host. Machine API routes and no auth. |
| `github` | `api.github.com/search/{repositories,issues}`; `/repos/<owner>/<repo>[/issues[/<id>]]` | 9/min and a shared 60/hour. Anonymous public REST reads. |
| `yc` | `yc-oss.github.io/api/meta.json`, `/api/{companies,batches,industries,tags}/<slug>.json`, `/api/changes/latest.json` | 12/min. The published static data needs a robots decision. Use batches when all companies exceed the 4 MB maximum. |

The exact query-key policy lives in `config/sources.yaml`. See the
[official HN Firebase API](https://github.com/HackerNews/API), the
[Algolia HN API](https://hn.algolia.com/api),
[GitHub REST documentation](https://docs.github.com/en/rest/repos/repos)
and the [YC OSS dataset documentation](https://github.com/yc-oss/api).
Product Hunt GraphQL and Reddit OAuth remain deferred. The generic GET contract does not accept credentials or
GraphQL bodies.

429 means slow or pause the connector, 451 means robots denied the path,
503 `ROBOTS_UNAVAILABLE` means wait for policy, and 402 means stop spending
on that run. Use smaller pages after 413. Typed 502/504 errors represent
unusable or unavailable sources. Honor upstream cooldowns.

### A3 Scouts and the A4 receiver

`POST /scout` accepts the Z0 `ScoutRequest` (`queries`, `sources`,
`page_budget`, `run_id`). It returns a Z0 `ScoutResponse` containing
`fetched` (successful Tools page replies, including cache hits) and
`ingested_card_ids` (acknowledged KB IDs only). Partial replies remain HTTP
200. Use `X-Scout-Outcome`, `X-Scout-Collected`, `X-Scout-Receiver` and, when
present, `X-Scout-Receiver-Status` to inspect collection and receiver status.
Unknown sources or invalid input return 422. Without `TOOLS_URL`, readiness
and collection return 503.

| Source | A3 HTTPS URL and query | Scheduled limit and UTC time | Identity |
|---|---|---|---|
| Hacker News | `hn.algolia.com/api/v1/search_by_date`, `query,tags,page,hitsPerPage,numericFilters`; Stories on demand and Show HN on schedule | 6 pages × 30, every 6 hours | Algolia `objectID` |
| GitHub | `api.github.com/search/repositories` and `/search/issues`, `q,sort,order,per_page,page`; public repos and non-PR issues | 6 combined requests × 25, daily at 02:20 | `repo:<id>` and `issue:<id>` |
| YC OSS | `yc-oss.github.io/api/batches/<slug>.json`, no query; default slugs in `config/sources.yaml` | 4 batches × at most 300 records, Mondays at 03:40 | Dataset company `id` |

The collector posts JSON-mode requests only to internal `TOOLS_URL/fetch`.
It shares A2's run ID across calls, caps attempts at the lowest A2 page
fallback of 20, and has a 100-second collection deadline. A 402 stops the
run. A 451 stops that source. A 429 defers the source, except one retry
within the attempt cap when Tools supplies a valid delay of at most two
seconds. A2 upstream 429 responses can omit the hint. For those responses
the collector uses a 60-second local defer. Independent sources continue.
Five consecutive technical failures open a five-minute circuit within that
process. Deployment and Job processes rely on Tools for their shared quotas.
A2 owns provider retries, caching, robots checks and destination policy.

Run a bounded live sample from the checkout with no provider keys or LLM:

```bash
PYTHONPATH=services/scouts/src:services/tools/src .venv/bin/python scripts/smoke_a3.py --live hackernews github yc
```

With only Tools running in the Compose project, this exports one HN page
as RawItem JSONL to an operator-controlled temporary file:

```bash
docker compose up -d tools
docker compose run --rm --no-deps scouts python -m scouts --source hn --pages 1 --emit-raw > /tmp/scout-hn.jsonl
```

Repeat with `--source github` or `--source yc --batch <slug>`. Omit
`--emit-raw` for summary-only scheduled execution. For a bare image run,
mount `config/sources.yaml` and set `SCOUTS_SOURCE_CONFIG` to its path.

A4 receives shared `RawItem{source, external_id, url, payload, fetched_at}`.
The payload stores `kind,title,text,provenance` and optionally
`published_at,updated_at,website`. Provenance contains `requested_url`,
`content_location` (validated Tools header, or null), and `injection_flags`.
`fetched_at` comes from Tools and remains separate from upstream dates.
Records need a supplied public URL and stable native ID. HN entries with
no URL and YC entries with neither a profile URL nor a website are dropped.
A4 should stage by `(source, external_id)` and keep provenance while deduping
and building cards. Enable `SCOUTS_PUBLISH_ENABLED=true` with internal
`KB_URL=http://kb:8000` in the Deployment and CronJobs only once KB accepts
a JSON array of `RawItem` at `POST /ingest` and returns a durable
`IngestResponse{added,duplicates,dropped,card_ids}`. Scout supplies
`Idempotency-Key: scout:<run_id>` and does not retry the write. The current
KB 501 produces no card IDs. Default CronJobs write summaries only. Their
temporary collected records are discarded at process exit.

#### A3 Calico Job acceptance

Use the existing dedicated Calico profile and A0 namespace/Secrets.
Build and load the A3 Scout image at the exact tag rendered by the dev
overlay. The PR does not publish it. The Tools image must also be
available at its rendered tag and Ready. With the dedicated profile
running, the following builds and loads only Scouts. Apply the overlay
after the remaining A0/A1/A2 images are available:

```bash
scout_image=$(kubectl kustomize k8s/overlays/dev | awk '$1 == "image:" && $2 ~ /idea-validator-scouts:/ {print $2; exit}')
test -n "$scout_image" &&
docker build -f services/scouts/Dockerfile -t "$scout_image" . &&
minikube -p idea-validator image load "$scout_image"
```

Run the Job from the repository root:

```bash
test "$(kubectl config current-context)" = idea-validator &&
kubectl --context idea-validator get namespace idea-validator &&
kubectl --context idea-validator -n idea-validator rollout status deployment/tools --timeout=120s &&
kubectl --context idea-validator -n idea-validator create job --from=cronjob/scout-hn scout-hn-a3-verify &&
kubectl --context idea-validator -n idea-validator wait --for=condition=complete --timeout=120s job/scout-hn-a3-verify &&
kubectl --context idea-validator -n idea-validator logs job/scout-hn-a3-verify
```

Expect an exit-zero Job, one or more successful HN Tools pages under
normal source availability, and receiver disabled. Correlate the Job's
summary and Tools traces. Apply this check to the other CronJobs as
needed. The manifest gate and local image run leave live Calico acceptance
pending.

### A2 cluster policy check

On the dedicated Calico profile, apply the dev overlay after provisioning
the A0 namespace and Secrets and making the pinned Tools and KB images
available. Confirm both Deployments are Ready. From the project checkout
run `scripts/netpol_test.sh`. It verifies context and namespace and then
makes one bounded HTTPS request per pod to the approved Firebase API.
Expected output is Tools HTTP 200 and KB DNS success with an HTTPS
connection denial. A missing profile, unresolved DNS or an unavailable
public source prevents a policy result.

Free, offline model for development (`LLM_BACKEND=direct` with alias `local-dev`, or `SCORER_BACKEND=ollama`).

```bash
ollama serve &                                   # if not running as a service
ollama pull llama3.2                             # agent dev model (already present on the reference machine)
ollama pull qwen2.5:1.5b                         # base scorer for Z4 (≈1 GB) — pull when Z4 starts
curl -s localhost:11434/api/tags | head
```
From containers use `http://host.docker.internal:11434` (Compose adds `extra_hosts: host-gateway`).

**Scorer (M10) on the host** (about 30 s per score on a laptop CPU):
```bash
OLLAMA_BASE_URL=http://127.0.0.1:11434 SCORER_BACKEND=ollama LLM_BACKEND=direct \
  uvicorn scorer.main:app --app-dir services/scorer/src --port 8010   # from the repo root
python scripts/scorer_check.py --url http://127.0.0.1:8010            # ten fixture pairs
```
`--record eval/behaviour/cassettes/scorer_base.jsonl` (instead of `--url`, same variables) records the model's replies again. The hosted fallback needs `GEMINI_API_KEY` with `LLM_BACKEND=direct`, or M5; without it a failed local score abstains. In Compose, Ollama must listen where the container can reach it (`OLLAMA_HOST=0.0.0.0` exposes it to your network, so use a trusted one).

**Validators (M9)** need M6 (`KB_URL`) and M10 (`SCORER_URL`). The A1 M6 fixture returns an empty index. A4 supplies real evidence. Tests use `common.fakes.FakeKB` and `FakeAnalyst`. Without M5 or `LLM_BACKEND=direct` the effort estimate is the middle of the code's band. With one CPU model keep `VALIDATORS_SCORER_CONCURRENCY=1`, and give each request up to 600 s.
```bash
pytest -q services/validators eval/behaviour       # no model needed
```

**Critic (M12)** answers `/rail/input`, `/scan` and (with `config/budgets.yaml`) `/policy/approval` on its own. `/check` uses M6 (`KB_URL`), and the A1 empty index can only report missing evidence; without a model (M5, or `LLM_BACKEND=direct`) claims that pass the code checks are `unverifiable`.
```bash
KB_URL=http://127.0.0.1:8005 LLM_BACKEND=direct uvicorn critic.main:app --app-dir services/critic/src --port 8012   # from the repo root
pytest -q services/critic eval/behaviour           # no model needed
```

**Ideation (M8)** needs M6 (`KB_URL`) and a model (M5, or `LLM_BACKEND=direct`). Without `KB_URL` or the prompts it stays unready; with M6 down `/gap-analyze` answers 503. Prompts are read from `IDEATION_PROMPTS_DIR` (the repo folder locally, the `prompts` ConfigMap in the cluster).
```bash
pytest -q services/ideation eval/behaviour         # no model, no M6 needed
```

**Orchestrator (M3)** needs Redis, M2 (`PROFILE_URL`), M6 (`KB_URL`), M8, M9, M11 and M12; a Discover run also needs M7 (`ANALYST_URL`). A1 supplies dev stubs and the Validate demo above. The tests exercise both workflows against fakes. `POST /ideas/{id}/challenge` and `/whatif` need `X-User-Id` too. Compose, the A1 smoke and the dev overlay set `ORCH_READY_REQUIRES=profile,verdict`. `POST /runs` and calls to `/runs/{id}` need the `X-User-Id` header. Run one replica.
```bash
pytest -q services/orchestrator eval/behaviour     # no model, no M2 needed
docker compose up -d redis && pytest -q -m integration services/orchestrator
```

## 8. Cleanup, teardown and disk space

Check: `df -h ~` and `docker system df`.

Routine (safe):
```bash
docker image prune -f              # dangling images
docker builder prune -f            # build cache
```

Project teardown (frees everything this project created):
```bash
minikube delete -p idea-validator  # deletes ONLY this project's cluster
rm -rf .venv                       # Python deps (~1 GB)
rm -rf services/ui/node_modules    # UI deps
docker compose down -v             # dev containers + volumes
docker images | grep idea-validator | awk '{print $3}' | xargs -r docker rmi -f
ollama rm qwen2.5:1.5b             # optional
```

## 9. Claude Code (optional)

Zain runs phases with headless Claude Code sessions (`scripts/run-phase.sh <PHASE>`, `docs/workflow.md` §5). `CLAUDE.md` is git-ignored (personal), so a new user creates their own at the repo root. Minimal template:

```markdown
# CLAUDE.md
Project: Idea Generator with Go / No-Go (CS4032). I am <name>, owner of modules <list> (docs/work-distribution.md).
Always read before working: docs/workflow.md (process), docs/requirements.md (IDs), docs/architecture/architecture.md,
docs/conventions.md, my plan docs/implementation-plan-<me>.md.
Rules: spec -> plan -> implement -> test subagent -> docs -> PR; never push to main; edit only my files;
LLM never decides the verdict; every score cites evidence ids; no secrets; use .venv.
```
Requires the `claude` CLI (`npm i -g @anthropic-ai/claude-code`) and `jq` for log viewing (`sudo apt install jq`).

## 10. Jenkins and GHCR

On the dedicated delivery host, build the tooling image and join it to the
Docker network used by the project cluster. Find that network with
`docker inspect idea-validator --format '{{range $name, $network := .NetworkSettings.Networks}}{{println $name}}{{end}}'`.
Configure the job as a Pipeline script from SCM using this repo, branch
`*/main`, and script path `Jenkinsfile`. The first build registers SCM polling and the nightly timer.

```bash
docker build -f ci/jenkins/Dockerfile -t idea-validator-jenkins:a0 .
# Set PROJECT_NETWORK to the network used by the dedicated cluster.
docker run -d --name idea-validator-jenkins --network "$PROJECT_NETWORK" \
  --group-add "$(stat -c '%g' /var/run/docker.sock)" -p 127.0.0.1:8080:8080 \
  -v idea-validator-jenkins-home:/var/jenkins_home \
  -v /var/run/docker.sock:/var/run/docker.sock idea-validator-jenkins:a0
```

Complete the Jenkins setup wizard locally and install Pipeline, Git and
Credentials Binding. Give the dedicated worker access to the project
Docker daemon. Configure the Jenkins Secret file credential `kubeconfig`
from a project-context export, written privately outside the checkout.

```bash
(
  umask 077
  kubectl --context idea-validator config view --minify --flatten --raw > "$HOME/idea-validator-jenkins.kubeconfig"
)
```

Ensure the exported server address is reachable over the project Docker
network and matches the API server certificate. A loopback address in a host
export needs the dedicated control-plane endpoint and a matching TLS name.
Upload the file through Jenkins Credentials. The release job checks main ancestry and the labeled project context before touching the cluster.

```bash
scripts/push_images.sh --dry-run
```

The Jenkins release binds the `ghcr-token` username/token credential, scans
all SHA-tagged source images and uploads them before deployment. Its worker
must trust the certificate for `https://idea-validator.local` and reach the
dedicated Ingress at that name. Provision the existing project Secrets and
the `a10-ingress-tls` Kubernetes TLS Secret with the worker-trusted certificate.
Keep the scorer GGUF artifact in Zain’s model-release flow.

The pipeline's two rehearsal modes exercise tests and rendering without a
kubeconfig or GHCR token. A release records the accepted SHA only after
rollout and TLS smoke. Rollback preserves the data stores. See the
[A10 acceptance record](specs/A10-delivery-hardening.md) for the live
rollback, policy and HPA drivers and the Z10 nightly prerequisites.

## 11. Fine-tuning environment (Colab/Kaggle)

Not installed locally (no GPU, saves disk), and no ML library goes into `.venv` or a service image. The data scripts and the comparison run from the repo virtualenv; the commands are in [`jobs/finetune/README.md`](../jobs/finetune/README.md). Open [`jobs/finetune/train.ipynb`](../jobs/finetune/train.ipynb) in Google Colab or Kaggle with a free **T4 GPU**; it installs the versions pinned in `train_config.yaml`. It needs `data/train.jsonl`, `data/val.jsonl` and `data/split-report.json` (not the test set). Then follow [`export_gguf.md`](../jobs/finetune/export_gguf.md) for the GGUF, the GitHub Release asset, the `scorer-model:v1` image and the switch to `scorer-lora@v1`.

## 12. Verify your setup and PR checks

From the repository root, run the same gates as the `pull_request` workflow.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy libs services
.venv/bin/python scripts/check_registry.py
.venv/bin/python -m common.contracts.export --check
docker compose config --quiet
scripts/validate_manifests.sh   # kubectl 1.37.2, kubeconform 0.8.0, pinned 1.37 schemas
.venv/bin/python scripts/image_matrix.py --tsv
```

In **Settings → Branches / Rulesets**, a repo admin should require PRs and
one approving review from the other member, conversation resolution and
these stable `pr-checks` job names on `main`:

- `Python checks`
- `Platform manifests`
- `Image build and scan`

The image result depends on discovery and every matrix build and CRITICAL
Trivy scan. Individual matrix job names vary by source image. Verify the exact
contexts offered by GitHub after a run and demonstrate that a failed check
blocks merge. A5 adds the retrieval quality gate and A9 adds UI lint, types
and component tests when their inputs exist.

## 13. Troubleshooting

| Problem | Fix |
|---------|-----|
| `permission denied` on `/var/run/docker.sock` | `sudo usermod -aG docker $USER`, log out/in |
| minikube fails: not enough memory | lower `--memory`, close other apps, or `minikube -p idea-validator stop` other profiles |
| NetworkPolicy has no effect | cluster not started with `--cni=calico`; recreate the profile |
| `ImagePullBackOff` | image not pushed to GHCR or package not public; or use `minikube image load` |
| Pods `Pending` | `kubectl describe pod …` — usually CPU/memory requests too high for the node |
| Gemini `429` | free-tier rate limit: wait, rely on caching/cassettes, or use `local-dev` alias |
| Disk full | §8 routine cleanup; check `docker system df` |
| `ollama` not reachable from containers | run `ollama serve` with `OLLAMA_HOST=0.0.0.0` and use `host.docker.internal` |

### A4 Knowledge Base and Z9 evidence

Use a **new local Compose project** with unused Postgres and KB ports.
Build the A4 KB image with the committed snapshot, then start KB and load
the snapshot. The migration service creates and upgrades the dedicated
`kb` database. Starting KB alone does not start Scouts or Tools.

```bash
docker compose -p idea-validator-z9-evidence up --build -d --wait kb
docker compose -p idea-validator-z9-evidence run --rm --no-deps kb \
  python -m kb.snapshot seed /snapshot/cards-20261129.jsonl.gz
curl --fail --silent http://127.0.0.1:8006/stats
curl --fail --silent http://127.0.0.1:8006/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"database backup verification", "k":5, "rerank":true}'
```

The project expects the default KB host port 8006 and optional
`POSTGRES_HOST_PORT` override for Postgres. Give M3, M9, M12 and
M8 `KB_URL=http://kb:8000` on the same Compose network or in Kubernetes.
Host processes use `KB_URL=http://127.0.0.1:8006`. Keep fixture environment
`KB_FIXTURE=false` (the default). FakeKB remains a test fixture.
For a real Scout-to-KB write, start Tools and Scouts in the same project
with `TOOLS_URL=http://tools:8000`, `KB_URL=http://kb:8000` and
`SCOUTS_PUBLISH_ENABLED=true`. The A1 smoke override sets
`KB_FIXTURE=true` and independently disables Scout publication.

For host maintenance, activate the project's DB environment without
printing credentials. Use `KB_DATABASE_URL` or the same `POSTGRES_*`
and `KB_DATABASE` settings as the app. With the model cache under
`.venv/a4-models`, use these commands in a disposable project database:

```bash
export PYTHONPATH=services/kb/src
export KB_MODEL_DIR="$PWD/.venv/a4-models"
.venv/bin/python -m kb.migrate
.venv/bin/python -m kb.snapshot stage .venv/a4-stage --limit 32
.venv/bin/python -m kb.snapshot stage .venv/a4-stage
.venv/bin/python -m kb.snapshot export data/snapshots/cards-20261129.jsonl.gz
.venv/bin/python -m kb.snapshot seed data/snapshots/cards-20261129.jsonl.gz
```

Use a fresh database for seeding. The embedded checksum sidecar is
validated before SQL writes. A repeat seed with the same checksum reports
zero growth, and seed refuses to replace a nonempty index. Snapshot
`idea-validator-kb-v1` contains normalized cards, source provenance,
excerpts, and precomputed 384-dimensional vectors. Raw API responses
and staging checkpoints stay local. Scout batch replay records live in
the source database and aren't copied to a new seeded database.

On the dedicated Calico cluster with enough capacity, load the A4 KB and
Scout images at the dev overlay tags and provision A0 Secrets. Apply the
dev overlay on a fresh KB database and seed before the first scheduled or
on-demand Scout write. Run and inspect the opt-in Job:

```bash
test "$(kubectl config current-context)" = idea-validator &&
kubectl --context idea-validator get namespace idea-validator &&
kubectl --context idea-validator apply -k k8s/overlays/dev &&
kubectl --context idea-validator -n idea-validator rollout status deployment/kb --timeout=180s &&
kubectl --context idea-validator apply -k k8s/overlays/dev/seed &&
kubectl --context idea-validator -n idea-validator wait --for=condition=complete --timeout=30m job/kb-seed &&
kubectl --context idea-validator -n idea-validator logs job/kb-seed
```

For scheduled ingestion, repeat the context and namespace checks:
```bash
test "$(kubectl config current-context)" = idea-validator &&
kubectl --context idea-validator get namespace idea-validator &&
kubectl --context idea-validator -n idea-validator create job --from=cronjob/scout-hn scout-hn-a4-verify &&
kubectl --context idea-validator -n idea-validator wait --for=condition=complete --timeout=32m job/scout-hn-a4-verify &&
kubectl --context idea-validator -n idea-validator logs job/scout-hn-a4-verify
```
Inspect its acknowledged IDs and KB stats. The existing three schedules publish directly
to KB and retain A2's Tools-only external routing. Use
`kubectl --context idea-validator -n idea-validator port-forward svc/kb 8006:8000`
to rerun the search and citation checks.

For A5 to reproduce the integration queries on the seeded corpus:
```bash
PYTHONPATH=services/orchestrator/src .venv/bin/python scripts/smoke_a4.py --url http://127.0.0.1:8006
```

### A6 Analyst and Discover

Seed the A4 KB first. Analyst reads that same PostgreSQL database and
writes only its derived snapshot in the `analyst` schema. Build Analyst,
start it and run the first recompute explicitly before waiting on readiness:

```bash
docker compose -p idea-validator-z9-evidence up --build -d analyst
docker compose -p idea-validator-z9-evidence exec -T analyst python -m analyst.store
curl --fail --silent http://127.0.0.1:8007/ready
```

Set `ANALYST_URL=http://analyst:8000` in the Orchestrator and Validators
on the project network and retain the real KB URL. M8 receives the
resulting typed niche and gap evidence via Discover. A local host
process can use port 8007. `ANALYST_DATABASE_URL` overrides the PostgreSQL
parts for host development. A1 Compose retains `ANALYST_FIXTURE=true`.

To reproduce the seeded verification in this Codespace:

```bash
docker compose --env-file .venv/a4-runtime/db.env -p idea-validator-a4-resume up -d --wait postgres
source .venv/a4-runtime/client.env
export ANALYST_DATABASE_URL="${KB_TEST_DATABASE_URL%/*}/a4_seed_test"
export KB_DATABASE_URL="$ANALYST_DATABASE_URL" KB_MODEL_DIR="$PWD/.venv/a4-models"
export PYTHONPATH=services/analyst/src:services/kb/src:services/orchestrator/src HF_HUB_OFFLINE=1
.venv/bin/python -m analyst.store --as-of 2026-11-29
.venv/bin/python scripts/smoke_a6.py
```

After loading the pinned Analyst image, applying the development overlay
and completing the A4 seed on the dedicated Calico cluster, verify the
packaged job and ready path:

```bash
test "$(kubectl config current-context)" = idea-validator &&
kubectl --context idea-validator get namespace idea-validator &&
kubectl --context idea-validator apply -k k8s/overlays/dev &&
kubectl --context idea-validator -n idea-validator create job --from=cronjob/analyst-recompute analyst-a6-verify &&
kubectl --context idea-validator -n idea-validator wait --for=condition=complete --timeout=240s job/analyst-a6-verify &&
kubectl --context idea-validator -n idea-validator logs job/analyst-a6-verify &&
kubectl --context idea-validator -n idea-validator rollout status deployment/analyst --timeout=90s
```

The CronJob runs every fifteen minutes. A changed KB index is unavailable
to Analyst until recompute publishes the corresponding complete snapshot.
For immediate refresh after an ingestion use the same CLI or the internal
`POST /recompute` route.
