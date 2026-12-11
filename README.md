# Idea Generator with Go / No-Go

[![pr-checks](https://github.com/Zain-Shykh/idea-validator/actions/workflows/pr-checks.yml/badge.svg?branch=main)](https://github.com/Zain-Shykh/idea-validator/actions/workflows/pr-checks.yml)

A multi-agent system that helps a student choose a software project. It collects products, niches and complaints from the YC directory, Hacker News, GitHub and Stack Exchange, then works in two modes:

- **Discover:** give your profile (skills, hours, team size, compute, goal) and get ranked ideas that fit you, including new ideas built from gaps in the data.
- **Validate:** bring an idea and get **GO / PIVOT / NO-GO / INSUFFICIENT EVIDENCE**, with the evidence behind it, what would change it, and how stable it is.

![A PIVOT verdict with decision gates, per-dimension scores and cited evidence](docs/screenshots/what-would-make-go.png)

## What is interesting here

- **The language model never decides the verdict.** Models score six dimensions. A deterministic, unit-tested [Verdict Engine](services/verdict) applies the rules in [`config/verdict.yaml`](config/verdict.yaml).
- **No evidence, no claim.** Every score cites card ids that exist in the knowledge base, or the agent abstains. A verdict needs complaints from at least 3 sources on 2 platforms.
- **One way out to the internet.** Only the tool service fetches pages or calls a hosted model, with an allow-list, `robots.txt` checks and rate limits.
- **Bounded agents.** Debate rounds, retries, timeouts and per-run budgets are capped.
- **Fine-tuned scorer.** Qwen2.5-1.5B with QLoRA, exported to GGUF and served on CPU by llama.cpp.
- **Operations built in.** Every step is traced, with versioned prompts and rubrics, run replay, drift reports and a dashboard.

## Status and limitations

A semester project for **CS4032 Software Construction and Development** at FAST-NUCES. All 14 modules run on a local Kubernetes cluster; it is not hosted anywhere.

**Verdict quality is weak.** Agreement with human labels on 40 test ideas is low, mostly because the evidence search finds too few complaints. The tuned scorer did not beat a constant guess on score error. See [`eval/results/`](eval/results/) and [`jobs/evaluation/`](jobs/evaluation/README.md). Treat verdicts as a demonstration of the pipeline, not as advice.

---

## Architecture at a glance

```mermaid
flowchart LR
    U(["Student"]) --> UI["M1 UI + Gateway"]
    UI --> OR["M3 Orchestrator"]
    OR --> ID["M8 Idea agents"]
    OR --> VA["M9 Validators (4 parallel scorers)"]
    VA --> SC["M10 Fine-tuned scorer"]
    OR --> VE["M11 Verdict Engine (rules, no LLM)"]
    OR --> CR["M12 Critic + Guardrails"]
    ID & VA & CR --> KB["M6 Knowledge Base (RAG)"]
    KB --- AN["M7 Niche + Trend Analyst"]
    SCT["M4 Scouts"] --> T["M5 Tool Layer (only internet exit)"]
    SCT --> KB
    OR -.-> OPS["M13 AgenticOps"]
```

14 modules, one container each, deployed on Kubernetes with GitHub Actions (PR checks) and Jenkins (delivery). Full design: [`docs/architecture/architecture.md`](docs/architecture/architecture.md).

| Layer | Tech |
|-------|------|
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| UI | React + Vite + TypeScript |
| Data | PostgreSQL 16 + pgvector (hybrid search), Redis |
| LLMs | Gemini (hosted, via M5), fine-tuned Qwen2.5-1.5B (QLoRA → GGUF on llama.cpp), Ollama for dev |
| Platform | Docker, Kubernetes (minikube + Calico), Kustomize, GitHub Actions, Jenkins, GHCR |

## Chat view

![Validating an idea from the chat view, with the live run activity below](docs/screenshots/chat.png)

## Quick start

Runs the application from the published images (release `417d2cb`). That release predates the chat view and Stack Exchange search; build the images from source to get them ([`docs/setup.md`](docs/setup.md)). Needs Docker, minikube, kubectl, Python 3.12, about 8 GB free RAM and 20 GB free disk, a Gemini API key and a GitHub token. Details: [`docs/setup.md`](docs/setup.md).

```bash
# 1. Clone and prepare
git clone https://github.com/Zain-Shykh/idea-validator && cd idea-validator
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e libs/common
cp .env.example .env     # set GEMINI_API_KEY, GITHUB_TOKEN, POSTGRES_PASSWORD, REDIS_PASSWORD, JWT_SECRET

# 2. Cluster and secrets
minikube start -p idea-validator --cni=calico --cpus=6 --memory=7g --disk-size=30g
minikube -p idea-validator addons enable ingress && minikube -p idea-validator addons enable metrics-server
kubectl config use-context idea-validator
kubectl apply -f k8s/base/namespace.yaml && scripts/create_secrets.sh idea-validator .env

# 3. Deploy
python -m ci.delivery.release render --revision 417d2cb3c193b548a698f3946e27cc9c73de3fec --manifest release.yaml
kubectl apply -f release.yaml
kubectl -n idea-validator wait --for=condition=Available deployment --all --timeout=900s

# 4. Load the card snapshot and compute the niches
kubectl kustomize k8s/overlays/dev/seed | sed 's/:a1eb49b/:417d2cb/' | kubectl apply -f -
kubectl -n idea-validator wait --for=condition=complete job/kb-seed --timeout=1800s
kubectl -n idea-validator create job --from=cronjob/analyst-recompute analyst-first

# 5. Open http://localhost:8088 and create an account
kubectl -n idea-validator port-forward svc/ui 8088:8080
```

The `k8s/overlays/dev` overlay on its own is a **demo mode** (no accounts, Discover or history); do not use it to try the product.

Checks: `ruff check . && ruff format --check . && mypy libs services jobs/finetune jobs/evaluation` · `python scripts/check_registry.py` (a changed rubric, prompt, budget or verdict rule needs a new version, then `--update`) · after a contract change `python -m common.contracts.export`, verified by `--check`.

Tests: `pytest -q` (unit + contract) · `pytest -m integration` (needs `docker compose up -d postgres redis`; the AgentOps tests also need `AGENTOPS_TEST_DATABASE_URL`, docs/setup.md §5) · UI: `cd services/ui && npm test`.

Evaluation, verdict tuning, run replay and drift: [`jobs/evaluation/README.md`](jobs/evaluation/README.md).

Fine-tuning the scorer (data scripts, Colab notebook, comparison): [`jobs/finetune/README.md`](jobs/finetune/README.md). The test labels were proposed by an AI and approved by both authors.

For Scout sources, a bounded live sample, scheduled Job verification and the A4 receiver, see [A3 Scouts setup](docs/setup.md#a3-scouts-and-the-a4-receiver).

## Repository layout

```text
docs/            requirements, architecture (+deviations), ADRs, specs, setup, resource measurements
libs/common/     shared contracts (Pydantic + JSON Schema), service bootstrap, trace/LLM/HTTP clients
services/        ui, gateway, profile, orchestrator, scouts, tools, kb, analyst,
                 ideation, validators, scorer, verdict, critic, agentops   (one Dockerfile each)
jobs/            ingestion, finetune, evaluation
rubrics/ prompts/ config/     versioned rubrics, prompts, weights/thresholds/budgets
eval/            labelled ideas, retrieval queries, behaviour cassettes, results
k8s/             Kustomize base + overlays          .github/workflows/  PR checks       Jenkinsfile  delivery
data/snapshots/  card data snapshot                 scripts/            helper scripts
```

## Documentation

| Doc | What |
|-----|------|
| [Requirements](docs/requirements.md) | Requirements with IDs |
| [Architecture](docs/architecture/architecture.md) | Design, diagrams, contracts, deployment |
| [Deviations](docs/architecture/deviations.md) | Changes from the designed architecture |
| [Decision records](docs/decisions/) | Why the main choices were made |
| [Specs](docs/specs/) | One spec, plan and test report per phase |
| [Setup](docs/setup.md) | Machine setup and running locally |
| [Conventions](docs/conventions.md) | Code, test, Docker and Kubernetes conventions |
| [AI-usage log](docs/ai-usage-log.md) | Where AI tools were used |

The project was built spec-first with heavy use of Claude Code: a spec and plan per phase, then code, tests and a pull request.

## Team

| Author | Modules |
|--------|---------|
| Muhammad Zain ([@Zain-Shykh](https://github.com/Zain-Shykh)) | Orchestrator, ideation, validators, scorer and fine-tuning, verdict, critic, AgentOps, shared library |
| Ahmad Jamal ([@ahmad12721](https://github.com/ahmad12721)) | UI and gateway, profile, scouts, tool layer, knowledge base and ingestion, analyst, platform |

## Data and ethics

Only official APIs or pages that allow it, `robots.txt` and rate limits respected, no private data, every card keeps its source URL. Fetched text is treated as data, never as instructions.
