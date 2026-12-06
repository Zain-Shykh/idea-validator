# Checklist — Requirement Progress

> Progress record for every requirement ID in [`requirements.md`](requirements.md). Updated **at the end of every phase** (each member ticks **only own rows**; `Both` rows are ticked when both parts are done).
> Tick = change `[ ]` to `[x]` and fill *Evidence* (test name, PR #, screenshot id, file). Partially done → `[~]` with a note.

## Summary

| Owner | Rows | Done | Partial |
|-------|-----:|-----:|--------:|
| Zain | 89 | 76 | 12 |
| Ahmad | 77 | 44 | 24 |
| Both | 54 | 8 | 34 |
| **Total** | **220** | **128** | **70** |

_Last updated 2026-12-01 (Z9 closed; model image and cluster check deferred, D-034). A4 corpus and clean/repeat seed verified locally. Live Calico and full S3 acceptance remain pending._

## Phase completion

| Zain phase | Done | Ahmad phase | Done |
|-----------|------|-------------|------|
| Z0 contracts | [ ] | A0 platform bootstrap | [~] |
| Z1 skeleton | [ ] | A1 skeleton | [~] |
| Z2 verdict | [ ] | A2 tool layer | [~] |
| Z3 rubrics+agentops | [ ] | A3 scouts | [~] |
| Z4 scorer | [ ] | A4 kb+ingestion | [ ] |
| Z5 validators | [ ] | A5 retrieval eval | [ ] |
| Z6 critic | [ ] | A6 niche analyst | [~] |
| Z7 orchestrator validate | [ ] | A7 profile/cache | [ ] |
| Z8 ideation+discover | [ ] | A8 gateway | [~] |
| Z9 fine-tuning | [ ] | A9 ui | [~] |
| Z10 eval+tuning | [ ] | A10 delivery hardening | [ ] |
| Z11 integration | [ ] | A11 report | [~] |
| Z12 report | [ ] | — |  |

## General rules

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [~] | GEN-1 | Both commit, review each other's PRs, can explain whole system | Both | all | 2026-12-06: Zain reviewed 13 of Ahmad's PRs; GitHub records no submitted review by Ahmad |
| [x] | GEN-2 | AI-usage log maintained | Both | all | 2026-12-06: AI-usage log kept: `docs/ai-usage-log.md`, one row per AI-assisted change. |
| [x] | GEN-3 | Data only via official APIs / allowed pages; robots.txt; no private data | Ahmad | A2, A3 | 2026-12-06: only official or public sources through the allow-list in the tools-policy ConfigMap: Hacker News Firebase and Algolia APIs, GitHub REST (anonymous), YC public JSON; robots.txt enforced for YC; no logins; the data audit removed contact-bearing records (spec A4) |
| [x] | GEN-4 | No keys/passwords committed; .env.example names only | Both | all 2026-12-06: `git ls-files` has no `.env`; a scan of tracked files for Gemini, GitHub and OpenAI key patterns found none; `.env.example` lists names only |
| [x] | GEN-5 | Uses GitHub, Actions, Jenkins, Docker, K8s, RAG, fine-tuning, AgenticOps | Both | all | 2026-12-06: All named tools are in use: GitHub and Actions, Jenkins, Docker, Kubernetes, RAG (M6), fine-tuning (M10t), AgenticOps (M13). |
| [x] | GEN-6 | Whole system on Kubernetes, one container per module | Both | Z1, A1, A10 | Seven A1 deployments and services render with Z1. Full live S2 is pending.; 2026-12-06: Fifteen Deployments, Postgres and Redis, all Ready on the cluster, one container per module. |
| [x] | GEN-7 | Schemas defined once (Pydantic), validated in/out, schema files in repo | Zain | Z0 | `libs/common/src/common/contracts/`, `libs/common/schemas/`, `test_contracts.py`, `test_export.py`; each service validates with these from Z1 |
| [x] | GEN-8 | /health and /ready on every service | Both | Z1, A1 | Common probes plus the UI image probes. Direct API tests and the isolated nine-service smoke passed. Full S2 is pending.; 2026-12-06: All pods Ready through their readiness probes on the cluster. |
| [x] | GEN-9 | Settings via env/ConfigMaps; no hard-coded localhost | Both | all | Z0: settings from env, no URL defaults (`test_settings.py`, `test_package_has_no_localhost`); 2026-12-06: settings come from env and ConfigMaps on the cluster (app-config, budgets, rubrics, verdict-config, tools-policy) |

## User capabilities

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | U1 | Sign up, log in, save profile; profile changes later recommendations | Both | A7, A8, A9, Z8 | Z8 (M3, M9, M11): another profile gives another verdict (`eval/behaviour/test_discover.py::test_profile_changes_the_verdict`); sign-up, log-in and saving in A7-A9; 2026-12-06 live: sign-up and profile saved in the cluster UI (U1-live-profile-saved.png) |
| [~] | U2 | Discover: ranked ideas each with verdict + short reason | Both | Z8, A9 | Z8: ranked cards with one reason each (`services/orchestrator/tests/unit/test_discover.py::test_ranking_rule`); UI A9; 2026-12-06 live: discovered ideas with verdicts in History (U2-live-discovered-ideas.png); ranked result screen not captured |
| [x] | U3 | Watch agents live: running agent, tool calls, spend | Both | Z7, A8, A9 | Z7: ordered `RunEvent`s with agent, tool calls and spend (`services/orchestrator/tests/unit/test_validate.py::test_event_stream`); gateway SSE and UI in A8, A9; 2026-12-06 live: running agent, tool calls and spend (U3-live-agents-running.png) |
| [~] | U4 | Approve/decline expensive deep search; cost stated, waits | Both | Z7, Z6, A9 | Z7: cost stated, waits, approve/decline recorded (`test_budget.py`); fake scouts; UI A9; 2026-12-06 live: not triggered; the deep search stayed within budget |
| [~] | U5 | Validate own idea; only result-changing questions asked | Both | Z7, Z8, A9 | Z7: only flipping questions asked (`test_clarify.py`); real intake agent Z8, UI A9; Z8: real intake agent (`services/ideation/tests/unit/test_agents.py`); long answers survive shortening; 2026-12-06 live: not triggered; no clarifying question was needed |
| [x] | U6 | Verdict card: verdict, gates, six scores + evidence links, weights, confidence, stability | Both | Z2, A9 | Z2 card; Z7 stores and publishes it with evidence ids (`test_validate.py::test_happy_path`); UI A9; 2026-12-06 live: verdict card (U6-live-verdict-card.png) |
| [x] | U7 | What would make this GO: concrete changes, apply one, v2 computed by engine | Both | Z2, Z8, A9 | Z8: proposals from M11, apply makes v+1 and a new Validate run (`services/orchestrator/tests/unit/test_whatif.py`); UI A9; 2026-12-06 live: PIVOT 67 -> applied change -> GO 82.5 (U7-live-*.png) |
| [x] | U8 | Challenge a claim: critic defends or removes | Both | Z6, Z8, A9 | Z8: defended or removed, M11 recomputes (`services/orchestrator/tests/unit/test_challenge.py`, `eval/behaviour/test_discover.py` with real M12 and M11); UI A9; 2026-12-06 live: critic removed a claim, verdict recomputed (U8-live-challenge.png) |
| [x] | U9 | History, versions, compare two ideas on six dimensions | Ahmad | A7, A9 | A7 owner-scoped history, versions and comparison verified. UI remains A9.; 2026-12-06 live: versions and six-dimension comparison (U9-live-history-compare.png) |
| [x] | U10 | INSUFFICIENT EVIDENCE card says what was missing, does not guess | Both | Z2, A9 | Z2 `missing`; Z7 carries it through a declined deep search (`test_budget.py`); UI A9; 2026-12-06 live: INSUFFICIENT EVIDENCE card with the missing platform (U6-live-verdict-card.png) |

## Workflows

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | WF-D1..D9 | Discover workflow (niches, ideator, gap analyst, skeptic, critic, ≤3 rounds, validate survivors, ranked result) | Zain | Z8 | Z8: `services/orchestrator/tests/unit/test_discover.py`, `test_state_machine.py`, `eval/behaviour/test_discover.py` (real M8, M9, M11, M12; cassettes; fake M2, M6, M7) |
| [x] | WF-V1..V9 | Validate workflow (intake/clarify, evidence + scout on demand, 4 parallel scorers, features, verdict, challenge, stability, card) | Zain | Z7 | Z5: WF-V3/V4 in M9; Z7: all steps in M3 (`test_validate.py`, `eval/behaviour/test_orchestrator.py` with real M9, M11, M12, M13); real intake and skeptic Z8, real KB and scouts Ahmad; Z8: real M8 intake, skeptic and concretizer; 2026-12-06: full Validate runs completed on the cluster through the UI and API, with the tuned scorer on all six scores |

## M1 Web UI and API Gateway

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M1-1 | UI: chat, live progress, verdict card, approval prompt, history (+profile, compare, challenge, what-if, ops page) | Ahmad | A9 | A9 UI component, runtime config and build checks. |
| [x] | M1-2 | API address set at runtime | Ahmad | A9 | A9 UI component, runtime config and build checks. |
| [x] | M1-3 | Login | Ahmad | A8 | A8 real Profile registration and JWT tests |
| [x] | M1-4 | Rate limits | Ahmad | A8 | A8 real Redis request windows, Retry-After and outage handling |
| [x] | M1-5 | Input validation | Ahmad | A8 | A8 typed public route requests and shared errors |
| [x] | M1-6 | UI component tests | Ahmad | A9 | A9 UI component, runtime config and build checks. |
| [x] | M1-7 | Gateway is the only entrance; browser never calls models/scouts | Ahmad | A8, A10 | A8 renders UI and Gateway Ingress backends only. Calico runtime pending.; 2026-12-06: only the Gateway is behind the Ingress; the UI egress policy allows the Gateway only; the UI calls relative paths |
| [x] | M1-8 | All public endpoints API-P1..P8 | Ahmad | A8 | A8 route and integration coverage for API-P1–P8 |

## M2 Profile, Session and Cache

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M2-1 | Postgres: users, profiles, ideas, versions, runs | Ahmad | A7 | A7 PostgreSQL integration, checkpoint and restart proof |
| [~] | M2-2 | Redis cache for verdicts and retrieval with TTL | Ahmad | A7, A4 | A7 verdict TTL/expiry verified. Retrieval cache pending. |
| [x] | M2-3 | Migrations | Ahmad | A7 | A7 Alembic migration, repeat upgrade and KB/Ops coexistence |
| [x] | M2-4 | Cache keys include profile + rubric versions | Both | Z0, Z7, A7 | Z0 key isolation for every input, A7 real Redis version misses |
| [~] | M2-5 | Cache hits visible | Both | Z3, Z7, A9 | M3 cache-hit event and A7 Profile counters verified. UI badge remains A9. |
| [x] | M2-6 | Layered backend (routes, services, repositories) | Ahmad | A7 | A7 internal routes, service rules and PostgreSQL repository |

## M3 Orchestrator

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M3-1 | Discover + Validate as testable state machines | Zain | Z7, Z8 | Z7: Validate; Z8: Discover (`services/orchestrator/tests/unit/test_state_machine.py`, `test_discover.py`, `test_z8_recovery.py`) |
| [x] | M3-2 | Parallel agents | Zain | Z7 | Z7: `test_validate.py::test_scorers_run_in_parallel` |
| [x] | M3-3 | Retries and timeouts | Zain | Z7 | Z7: `test_scoring.py`, `test_lifecycle.py` (every call has a time limit) |
| [x] | M3-4 | Stop at budget and ask the user | Zain | Z7 | Z7: `test_budget.py` (fake M2 and M4) |
| [x] | M3-5 | Re-run only what changed | Zain | Z7 | Z7: `test_cache.py::test_profile_change_rescores_feasibility_only`, `test_clarify.py` |
| [x] | M3-6 | Every decision traced | Zain | Z7 | Z7: `test_validate.py::test_trace_records`, step decisions equal the path |

## M4 Scouts

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M4-1 | ≥ 3 sources | Ahmad | A3 | A4 seeded and searched normalized evidence from HN, GitHub and YC. |
| [x] | M4-2 | Scheduled (CronJob) and on demand | Ahmad | A3 | Real on-demand path, all three packaged Job commands and strict dev render verified. Live Calico Job pending.; 2026-12-06: CronJobs scout-github, scout-hn, scout-yc on the cluster (scout-hn ran); on-demand path through Scouts |
| [x] | M4-3 | Per-source rate limits and failure handling | Ahmad | A3 | Scout tests cover page caps, 402 stop, 429 retry and defer, 451 denial and five-failure circuit. |
| [~] | M4-4 | Internet only through M5 | Ahmad | A3, A2 | Real caller fixture traverses Scouts and Tools. CronJobs lack the Tools egress selector. Live Calico pending. |

## M5 Tool Layer

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M5-1 | Connectors | Ahmad | A2 | A2 public HN, GitHub and YC routes configured. Optional GraphQL and OAuth deferred to A3.; 2026-12-06: HN (Firebase and Algolia), GitHub REST and YC JSON live; optional GraphQL and OAuth not built |
| [x] | M5-2 | Domain allow-list | Ahmad | A2 | Allow-list, DNS pinning, private address refusal and redirect fixtures in test_tools_a2.py. |
| [x] | M5-3 | Rate limits | Ahmad | A2 | Per-host rate and GitHub hourly limits, provider RPM and concurrency. Rate fixtures passed. |
| [x] | M5-4 | robots.txt | Ahmad | A2 | YC robots policy, deny/unavailable handling and redirect-cache recheck passed in fixtures. |
| [x] | M5-5 | Cache | Ahmad | A2 | Separate fetch and zero-temperature LLM caches, cache identity and zero-work accounting tested. |
| [x] | M5-6 | Sanitiser stripping instructions aimed at models | Ahmad | A2 | Preserves legitimate structured source text while removing markup and instruction patterns. Fixture verified. |
| [x] | M5-7 | NetworkPolicy: only M5 reaches the internet | Ahmad | A2, A10 | Scoped Tools egress validated in rendered YAML. Live Calico proof pending.; 2026-12-06: Calico run: only Tools reaches the internet (`docs/evidence/netpol-test-20261206.txt`). |
| [x] | M5-8 | POST /fetch | Ahmad | A2 | Live approved Firebase returned 200 via M5. Contract and failure behavior covered by fixtures. |

## M6 Knowledge Base / M6i Ingestion

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M6-1 | Searchable memory; source of every evidence | Ahmad | A4 | Disposable pgvector and seeded corpus. Provenance and citation tests. |
| [x] | M6-2 | Hybrid search with reranking | Ahmad | A4 | Keyword and cosine top 50, reciprocal-rank fusion and CPU MiniLM reranker. |
| [x] | M6-3 | Filters by date, source, niche | Ahmad | A4 | Combined date/source/niche filter tested against pgvector. |
| [x] | M6-4 | Card ids for citations | Ahmad | A4 | Stable card and chunk IDs verified on seed and replay. |
| [x] | M6-5 | Freshness and coverage tracking | Ahmad | A4 | Source and niche counts, known-date freshness, actual last ingestion and index version. |
| [x] | M6-6 | Retrieval quality on ≥ 20 hand-written queries | Ahmad | A5 2026-12-06: gate job in `pr-checks.yml` with baseline `eval/retrieval/baseline.json` (judged by ChatGPT, reviewed by Zain; not judged independently by two people) |
| [x] | M6-7 | POST /search | Ahmad | A4 | Typed real M3 search client and 0–1 similarity. |
| [x] | M6i-1 | Dedupe, chunk, embed, index | Ahmad | A4 | 1,648 unique cards and 2,296 real embedded chunks. |
| [x] | M6i-2 | Repeatable without duplicates | Ahmad | A4 | Transactional replay/conflict tests and zero growth on snapshot repeat seed. |
| [x] | M6i-3 | ≥ 1,500 cards from ≥ 3 sources | Ahmad | A4 | Local corpus has 658 HN, 376 GitHub and 614 YC cards. |
| [x] | M6i-4 | ingestion_runs recorded | Ahmad | A4 | Committed ingestion_runs receipts verified across app restart. |

## M7 Niche and Trend Analyst

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M7-1 | Named niches (clustering) | Ahmad | A6 | Seeded deterministic recompute produced 35 niches. |
| [x] | M7-2 | Monthly time series | Ahmad | A6 | Twelve complete upstream-date months checked through M3 Peers. |
| [x] | M7-3 | Rising / flat / saturated | Ahmad | A6 | Threshold and sparse-history fixtures passed. |
| [x] | M7-4 | Gaps list feeding M8 and M9 | Ahmad | A6 | 75 candidate gaps and 85 resolved KB citations; actual Discover step checked. |

## M8 Idea Generator

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M8-1 | Ideator, Gap Analyst, Skeptic debate | Zain | Z8 | Z8: `services/ideation/tests/unit/test_agents.py`, `eval/behaviour/test_discover.py` (hand-written cassettes, fake M6) |
| [x] | M8-2 | Limited debate rounds | Zain | Z8 | `services/orchestrator/tests/unit/test_discover.py::test_debate_never_exceeds_three_rounds` |
| [x] | M8-3 | Every idea cites gap evidence | Zain | Z8 | `test_agents.py::test_ideas_without_offered_gap_evidence_are_rejected`, `services/orchestrator/tests/unit/test_discover.py::test_idea_without_existing_gap_evidence_is_dropped` |
| [x] | M8-4 | Ideas defeated with evidence dropped | Zain | Z8 | `services/orchestrator/tests/unit/test_discover.py::test_only_supported_fatal_objections_drop` |
| [x] | M8-5 | No renamed copies; respects student hours | Zain | Z8 | `services/orchestrator/tests/unit/test_discover.py::test_renamed_copy_is_dropped_as_duplicate`, `::test_idea_over_the_students_hours_gets_a_feasibility_objection` (threshold untuned, Z10) |

## M9 Validation agents

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M9-1 | Four scorers in parallel (six dimensions) | Zain | Z5, Z7 | Z5: four scorers; Z7: called in parallel (`test_validate.py`); one CPU model serialises scoring (D-010) |
| [x] | M9-2 | Own rubric, tools, output schema each | Zain | Z5 | Z5: own rubrics, KB/analyst queries and feature schema per scorer (`services/validators/src/validators/scorers/`; D-012) |
| [x] | M9-3 | Computed features + model judgment | Zain | Z5 | Z5: `test_features.py`, `test_gate_inputs.py`; model judgment through M10 (fake KB and analyst) |
| [x] | M9-4 | Every score cites evidence ids, else abstain | Zain | Z5 | Z5: `test_scoring.py::test_scores_cite_only_retrieved_ids`, `test_validators.py::test_empty_source_abstains` (fake KB) |

## M10 Scoring Model / M10t Fine-tuning

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M10-1 | Fine-tuned 1B–3B (LoRA/QLoRA) in own container | Zain | Z4, Z9 | Z4: own container serving the base model. Z9: `scorer-lora@v1` served by the scorer in the laptop cluster, 2026-12-03 (spec Z9 C4); Z11: base model served on the cluster from the import path; 2026-12-06: the cluster scorer now serves the tuned scorer-lora@v1 (M10-live-tuned-scorer.png). The GGUF was already on the models PVC and its sha256 matches the release asset. The image ghcr.io/zain-shykh/idea-validator-scorer-model:v1 (digest sha256:032d0ffe…) was built from the release GGUF and pushed; k8s/overlays/dev now includes the jobs/finetune/k8s-lora component, so every overlay built on it (a7 to a10, the Jenkins release) serves scorer-lora@v1. The Job model-import-lora-v1 ran on the cluster. The GHCR packages are private |
| [x] | M10-2 | POST /score, /health, /ready | Zain | Z4 | Z4: `services/scorer`, `test_api.py`; probes green on minikube |
| [x] | M10-3 | Schema validation, retry once, hosted fallback logged | Zain | Z4 | Z4: `eval/behaviour/test_scorer_cassettes.py` (live hosted call not verified: no key, M5 not built) |
| [x] | M10-4 | Comparison base vs fine-tuned vs hosted | Zain | Z9 | Z9: `evaluate.py`; three-model run (`eval/results/finetune-comparison.md`) on AI-proposed labels approved by both (Z9-28) |
| [x] | M10-5 | No weights in git; requests/limits measured | Zain | Z9, Z11 | Z4: base model measured (spec Z4 C4). Z9: no-weights check (`test_packaging.py`); tuned weights published as a release asset, not in git ([release](https://github.com/Zain-Shykh/idea-validator/releases/tag/scorer-lora-v1)); final limits Z11; 2026-12-06: requests and limits measured (docs/evidence/resources.md); weights are release assets, not in git |
| [x] | M10t-1 | Data, scripts, documented commands in repo | Zain | Z9 | Z9: data, split and scripts in `jobs/finetune/`; documented commands. Test labels are AI-proposed, approved by both (Z9-28) |

## M11 Verdict Engine

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M11-1 | Fixed rules, plain code, no LLM | Zain | Z2 | `test_purity.py` |
| [x] | M11-2 | Deterministic | Zain | Z2 | `test_properties.py`, `test_edge_cases.py` |
| [x] | M11-3 | Rules in a ConfigMap | Zain | Z2 | `test_api.py::test_changing_the_file_changes_behaviour`; cluster check, spec Z2 C3 |
| [x] | M11-4 | Unit tests: every gate, threshold edge, sensitivity, what-if | Zain | Z2 | `services/verdict/tests/unit/` (100 % coverage) |
| [x] | M11-5 | POST /verdict, /whatif | Zain | Z2 | `test_api.py` |

## M12 Critic and Guardrails

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M12-1 | Claim check against evidence (/check) | Zain | Z6 | Z6: `test_check.py`, `eval/behaviour/test_critic.py` (fake KB, hand-written cassettes) |
| [x] | M12-2 | Injection defence (fetched text is data) | Zain | Z6 | Z6: `eval/behaviour/test_critic_injection.py`, `test_injection.py`; own rules only (D-013) |
| [x] | M12-3 | Input rail | Zain | Z6 | Z6: `services/critic/tests/unit/test_rail.py`, `test_adversarial.py` |
| [x] | M12-4 | Approval above budget | Zain | Z6, Z7 | Z6 rule; Z7: M3 asks and records the decision (`test_budget.py`) |

## M13 AgenticOps

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M13-1 | Tracing per run (/trace, /runs/{id}/trace) | Zain | Z3 | `services/agentops`, `test_trace.py::test_thousand_records_ten_runs`, `test_postgres.py`; client from Z0 |
| [x] | M13-2 | Budgets | Zain | Z3, Z7 | Z3 budget file; Z7 enforcement in M3 (`test_budget.py`); M5 enforcement is A2 (AO-2) |
| [x] | M13-3 | Prompt and rubric registry | Zain | Z3 | `common/registry.py`, `scripts/check_registry.py`, `GET /registry` (`test_check_registry.py`, `test_api.py`); CI wiring proposed for A0 |
| [x] | M13-4 | Evaluation harness | Zain | Z10 | Z10: `jobs/evaluation/run_eval.py`, `tune.py`, eval Job; tested on fakes only: no labels, real KB or cluster run (spec Z10 C6); 2026-12-06: the eval Job ran on the cluster over 40 ideas (eval/results/eval-cluster-25d431d.json) |
| [x] | M13-5 | Drift reports | Zain | Z10 | Z10: `drift.py`, CronJob, `eval_runs`, `/drift/latest` (`test_drift.py`, `test_postgres.py`); no report on real data yet; 2026-12-06: drift-report CronJob and a drift Job ran; report on the seeded real cards (SS-16) |
| [x] | M13-6 | Dashboard | Both | Z3, A9 | Z3: `GET /summary` (`test_summary.py`); UI page A9; 2026-12-06: Operations page in the UI (SS-15) |

## M14 Platform

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | M14-1 | Protected main + PRs | Ahmad | A0 | Branch reports protected. Admin confirmation of the required checks and review settings is pending.; 2026-12-06: see GIT-1; required checks set by API on 2026-12-06; 2026-12-06: main is protected with five required checks and one review (see GIT-1) |
| [x] | M14-2 | GitHub Actions on every PR | Ahmad | A0 | `.github/workflows/pr-checks.yml` passes actionlint. Hosted run evidence is tracked in the A0 PR.; 2026-12-06: pr-checks run on every PR (21 checks, e.g. PR #63) |
| [x] | M14-3 | Jenkins for delivery | Ahmad | A0, A10 | `ci/jenkins/Dockerfile` builds. The polling skeleton is in `Jenkinsfile`. Live delivery awaits Jenkins setup and A10.; 2026-12-06: Jenkins release build #2 built, scanned, pushed 15 images and deployed (docs/evidence/jenkins-release-417d2cb.log) |
| [x] | M14-4 | One Docker image per module | Both | Z1, A1 | A1 adds seven separate source images. Discovery now lists 14. See A1 PR for hosted builds.; 2026-12-06: Sixteen images, one per module, on GHCR. |
| [x] | M14-5 | Full K8s deployment with rollout and rollback | Ahmad | A10 | 2026-12-06: Deployed to minikube by the Jenkins release (build #2); rolling update with maxUnavailable 0 and a rollback in SS-6. |

## Data contracts

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | DATA-1 | Idea card schema | Zain | Z0 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-2 | Student profile schema | Zain | Z0 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-3 | Evidence item schema | Zain | Z0 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-4 | Dimension score schema | Zain | Z0 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-5 | Verdict schema (+missing, gate_details, flips) | Zain | Z0, Z2 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-6 | Trace record schema | Zain | Z0 | `test_contracts.py::test_guide_example_validates` |
| [x] | DATA-7 | Fine-tuning JSONL format | Zain | Z9 | Z0: schema. Z9: `jobs/finetune/data/all.jsonl`, 402 rows (`test_build_dataset.py`, `test_committed_data.py`) |
| [x] | DATA-8 | Rubric files: anchors 0–5 + example per level | Zain | Z3 | `rubrics/*.yaml`, `test_registry.py::test_repo_rubrics_are_complete` |
| [x] | DATA-9 | Storage model (app, kb, ops, Redis, files) | Both | A4, A7, Z3 | A7 app and Redis, A4 KB and Z3 Ops. Cluster runtime verification pending.; 2026-12-06: on the cluster: Postgres (app, kb, ops) and Redis with PVCs, trace and model volumes |

## API

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | API-P1 | POST /auth/register, /auth/login | Ahmad | A8 | A8 public registration and login against A7 |
| [x] | API-P2 | GET, PUT /profile | Ahmad | A8 | A8 scoped read and versioned update against A7 |
| [x] | API-P3 | POST /discover, /validate | Both | A8, Z7 | A8 starts real M3 Validate and Discover in integration |
| [x] | API-P4 | GET /runs/{id}, /runs/{id}/events (SSE) | Both | A8, Z7 | A8 owned run status and real Redis SSE replay/live delivery |
| [x] | API-P5 | POST /runs/{id}/answer, /approve | Both | A8, Z7 | A8 action forwarding, 202 success and real M3 state conflict |
| [x] | API-P6 | POST /ideas/{id}/challenge, /whatif | Both | A8, Z8 | A8 real M3 challenge and proposal apply |
| [x] | API-P7 | GET /ideas, /ideas/{id}/versions, /compare | Ahmad | A7, A8 | A8 public history, verdict versions and comparison against A7 |
| [x] | API-P8 | GET /metrics | Both | Z0, A8 | A8 authenticated public Prometheus endpoint |
| [x] | API-I1 | M5 POST /fetch | Ahmad | A2 | Typed POST /fetch with source policy, sanitisation and Content-Location. |
| [x] | API-I2 | M6 POST /search | Ahmad | A4 | Real M3 and M9 client coverage against pgvector. |
| [x] | API-I3 | M10 POST /score | Zain | Z4 | Z4: `POST /score`, spec Z4 C3 |
| [x] | API-I4 | M11 POST /verdict, /whatif | Zain | Z2 | `test_api.py` |
| [x] | API-I5 | M12 POST /check | Zain | Z6 | Z6: `services/critic/tests/unit/test_api.py` |
| [x] | API-I6 | M13 POST /trace, GET /runs/{id}/trace | Zain | Z3 | `test_trace.py`, minikube smoke (spec Z3 C3) |
| [x] | API-I7 | /health, /ready everywhere | Both | Z1, A1 | A1 endpoint probes verified in Python and the Compose smoke. Full S2 is pending.; 2026-12-06: every pod Ready through its readiness probe on the cluster |

## Verdict rules

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | VE-1 | LLM never decides the verdict | Zain | Z2, Z7 | Z2 engine; Z7: `test_verdict_guard.py` |
| [x] | VE-2 | Six dimensions 0–5 + confidence + evidence ids, versioned rubric | Zain | Z3, Z5 | Z3 rubrics; Z5 six scores with confidence and KB evidence ids, `test_api.py::test_five_ideas_give_six_dimensions` (fake KB; real KB at S3) |
| [x] | VE-3 | Dimension definitions in rubrics | Zain | Z3 | `rubrics/*.yaml` (Z3), applied by the four scorers (Z5) |
| [x] | VE-4a | Evidence gate (≥3 sources, ≥2 platforms) → IE | Zain | Z2 | `test_gates.py` |
| [x] | VE-4b | Feasibility gate → NO-GO with hours gap | Zain | Z2 | `test_gates.py` |
| [x] | VE-4c | Risk gate → NO-GO with blocker named | Zain | Z2 | `test_gates.py` |
| [x] | VE-4d | Duplicate gate (unless Differentiation ≥ 3) → NO-GO with product named | Zain | Z2 | `test_gates.py` |
| [x] | VE-5 | Weighted score Σ w·s / 5, weights sum 100 | Zain | Z2 | `test_worked_example.py`, `test_oracle.py` |
| [x] | VE-6 | Goal weight presets | Zain | Z2 | `test_config.py` |
| [x] | VE-7 | GO rule (≥ T_go, no floor breach on first five) | Zain | Z2 | `test_scoring.py` |
| [x] | VE-8 | PIVOT rule naming weakest dimension | Zain | Z2 | `test_scoring.py` |
| [x] | VE-9 | NO-GO below T_no | Zain | Z2 | `test_scoring.py` |
| [x] | VE-10 | T_go 70, T_no 50, floor 1.5 then tuned | Zain | Z2, Z10 | Z2: starting values in `config/verdict.yaml`; Z10: `tune.py`; **not tuned** (no labels); 2026-12-06: starting values kept in the verdict-config ConfigMap; tuning recommended keeping them |
| [x] | VE-11 | Confidence formula, < 0.5 → IE | Zain | Z2 | `test_scoring.py::test_confidence_*` |
| [x] | VE-12 | Challenge penalties (−0.5 each, max −1.0, conf −0.1) | Zain | Z2, Z7 | Z2 penalties (`services/verdict/tests/unit/test_challenge.py`); Z7 passes only critic-supported objections (`test_validate.py`); the challenge endpoint is Z8 (API-P6); Z8: a removed claim only changes M11's input (`services/orchestrator/tests/unit/test_challenge.py`) |
| [x] | VE-13 | Sensitivity (±20 % weights, ±1 least-confident) → BORDERLINE | Zain | Z2 | `test_sensitivity.py` |
| [x] | VE-14 | What would make this GO (smallest change, re-run → new version) | Zain | Z2, Z8 | Z2 search; Z8: apply re-runs Validate on v+1 (`services/orchestrator/tests/unit/test_whatif.py`) |
| [x] | VE-15 | Decision order per Fig. 4 | Zain | Z2 | `test_gates.py::test_first_failing_gate_decides` |
| [x] | VE-16 | Worked example as unit test | Zain | Z2 | `test_worked_example.py`, `test_whatif.py` |

## Fine-tuning

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | FT-1 | Cheaper/faster/consistent goal stated | Zain | Z9 | Z9: `jobs/finetune/README.md`, spec Z9 A1 |
| [x] | FT-2 | ≥ 300 examples, all dims, all levels | Zain | Z9 | Z9: 402 rows from the real KB, all dimensions and levels overall (`data/report.json`); gaps per dimension in spec Z9 C4 |
| [x] | FT-3 | Hosted-drafted labels, ≥ 60 hand-checked and marked | Both | Z9 | Z9: 497 drafts by `gemini-flash-lite-latest` (Z9-21); 62 rows **AI-checked, not hand-checked** (Z9-23, D-033). The hand-check requirement is not met. Z9-28: Zain (40) and Ahmad (22) approved the AI proposals (`checked.csv`); 2026-12-06: 62 test rows with AI-proposed labels reviewed by the members: Zain 40, Ahmad 22 (`checked.csv`), 29 corrected. The labels were AI-proposed and then checked by people, not written by hand |
| [x] | FT-4 | Split by idea; no labelled-set ideas in training | Zain | Z9 | Z9: real split 293 train / 38 val / 62 test by idea; leakage assertions pass on the committed files (`test_committed_data.py`) |
| [x] | FT-5 | JSONL messages format | Zain | Z9 | Z9: `all.jsonl` rows validate as `FineTuneExample` and equal the served prompt (`test_build_dataset.py`) |
| [x] | FT-6 | LoRA/QLoRA 1B–3B on free GPU; settings recorded | Zain | Z9 | Z9: real QLoRA run on a free Colab T4, 2 epochs (Z9-24); settings and loss curves in `eval/results/finetune-train-log.json`; validation loss 1.130 → 0.852 (38 unchecked drafts) |
| [x] | FT-7 | Merge, GGUF, served behind /score; validate/retry/fallback | Zain | Z4, Z9 | Z4: GGUF served behind `/score` with validate/retry/fallback. Z9: tuned model merged and quantised to Q4_K_M, published ([release](https://github.com/Zain-Shykh/idea-validator/releases/tag/scorer-lora-v1)); served in the laptop cluster 2026-12-03 (spec Z9 C4); 2026-12-06: the cluster scorer now serves the tuned scorer-lora@v1 (M10-live-tuned-scorer.png). The GGUF was already on the models PVC and its sha256 matches the release asset. The image ghcr.io/zain-shykh/idea-validator-scorer-model:v1 (digest sha256:032d0ffe…) was built from the release GGUF and pushed; k8s/overlays/dev now includes the jobs/finetune/k8s-lora component, so every overlay built on it (a7 to a10, the Jenkins release) serves scorer-lora@v1. The Job model-import-lora-v1 ran on the cluster. The GHCR packages are private |
| [x] | FT-8 | Comparison table (MAE, within-1, valid JSON, real ids, latency, cost) + failure case | Zain | Z9 | Z9: `eval/results/finetune-comparison.md` (Z9-27); failure explanation drafted by AI, approved by both (Z9-29) |

## AgenticOps

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | AO-1 | Tracing under one run id + replay command | Zain | Z3, Z7, Z10 | Z0 client; Z3 storage; Z7 M3 tracing; Z10 replay (`agentops.replay`, `test_replay.py`, `test_replay_edges.py`; Validate runs, D-022) |
| [~] | AO-2 | Budgets (tokens, pages, steps, cost) in orchestrator and tool layer | Both | Z7, A2 | Z7 enforcement plus A2 page/step/token/cost reservations. Workflow and approval context remain a cross-owner follow-up. |
| [~] | AO-3 | Prompt and rubric registry; verdict records versions | Zain | Z3 | Z3: registry + version check; versions on verdicts since Z2; Z10 gives the evaluation a version bump needs, not run yet |
| [~] | AO-4 | Evaluation harness (agreement, confusion matrix, behaviour) as K8s Job + nightly Jenkins | Both | Z10, A10 | Z10: harness, behaviour checks, `k8s/base/eval-job.yaml`, `scripts/check_eval.sh` (`test_run_eval.py`, `test_check_eval.py`); not run in a cluster; nightly Jenkins is A10; Z11: eval Job ran in the cluster (no M2: exit 2; stand-in: fake report); no real result, Jenkins A10; 2026-12-06: eval Job ran on the full cluster, 40 ideas, gate exit 1 (`eval/results/eval-cluster-25d431d.json`); nightly Jenkins open; 2026-12-07: the nightly command ran by hand on the cluster with the tuned scorer: 40 ideas, 4 h 37 min, gate exit 1 (errors 2 vs 0; cited 0.85 vs 0.93), `eval/results/eval-nightly-tuned-417d2cb.json` |
| [x] | AO-5 | Drift reports after each ingestion | Zain | Z10 | Z10: drift job and endpoint, tested on stand-in data; not yet run on a real ingestion; Z11: drift Job ran in the cluster on the stand-in only; 2026-12-06: drift report on the seeded real cards, 8,712 cards (SS-16) |
| [x] | AO-6 | Dashboard (cost/verdict, latency/agent, cache hit, fallbacks, approvals, blocked injections) | Both | Z3, A9 | Z3: `/summary` and Prometheus metrics; dashboard page A9; 2026-12-06: Operations page in the UI shows all six panels (SS-15) |
| [x] | AO-7 | Behaviour tests: invalid JSON, tool timeout, empty source, poisoned page | Zain | Z10 | `eval/behaviour/test_failures.py` (the four cases, sockets refused); cassettes hand-written except `scorer_base.jsonl`; CI wiring is A0 |

## Verdict tuning and evaluation

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [~] | EVAL-1 | Labelled set (all case types), labelled independently by both | Both | Z10 | Z10: 40 ideas, label files and `resolved.csv` for all 40 (Z10-30, Z10-31). Not fully met: Zain's labels are AI-drafted and approved, not independent; 2026-12-06: 40 ideas labelled by both members (agreement 28/40, kappa 0.59, then resolved); Zain's labels were AI-drafted and reviewed by Zain, so they are not fully independent |
| [x] | EVAL-2 | Confusion matrix vs human verdicts | Zain | Z10 | Z10: matrix, κ and false GO computed by `run_eval.py` (`test_eval_metrics.py`); 2026-12-04: three runs; baseline matrix, κ 0.06, 5 of 40 ideas affected by a relevance timeout; 2026-12-06: baseline confusion matrix, kappa and false GO in the report section c |
| [x] | EVAL-3 | Tuning; false GO on human NO-GO reported separately | Zain | Z10 | Z10: `tune.py` (`test_tune.py`); 2026-12-04: `tune-1126849.md`, recommendation keep; 2026-12-06: tune.py ran; recommendation keep; false GO on human NO-GO reported separately in section c |
| [x] | EVAL-4 | Final values in ConfigMap; before/after matrices; no overfitting | Zain | Z10 | 2026-12-06: the verdict-config ConfigMap on the cluster holds the final values (T_go 70, T_no 50, floor 1.5); tuning kept them, so the after matrix equals the baseline matrix in report section c; no overfitting claim is made |
| [x] | EVAL-5 | Retrieval metrics on ≥ 20 queries + baseline gate | Ahmad | A5 2026-12-06: gate job in `pr-checks.yml` with baseline `eval/retrieval/baseline.json` (judged by ChatGPT, reviewed by Zain; not judged independently by two people) |

## Data collection and ethics

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | ETH-1 | Official APIs first; terms + robots.txt read | Ahmad | A2, A3 | A2 enforces approved routes and YC robots policy. A3 uses approved Algolia HN API, anonymous GitHub REST and YC OSS JSON. See D-029.; 2026-12-06: approved APIs only; robots.txt checked where a site is not an API (YC) |
| [x] | ETH-2 | Per-domain rate limits, clear User-Agent, caching, back-off | Ahmad | A2 | Source pacing, cooldown, bounded retries and cache tested with fixed User-Agent. |
| [x] | ETH-3 | No logins, no private data | Ahmad | A3 | Anonymous public routes only and repo and PR filters covered in Scout tests. No keys used during live smoke. |
| [x] | ETH-4 | Every card keeps source + URL; verdict card links them | Both | A4, A9 | 2026-12-06: Evidence cards have a required `url` (contracts `core.py`, `kb.py`); the verdict card links them (U6 screenshot). |
| [~] | ETH-5 | Fetched text is data, never obeyed | Both | A2, Z6 | Z6 scan plus A2 sanitizer and injection metrics. Connector/corpus provenance work follows. |
| [x] | ETH-6 | Card data snapshot | Ahmad | A4 | Checksummed cards-20261129.jsonl.gz clean and repeat seed verified. |

## Platform

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | GIT-1 | Protected main: PR only, required checks, 1 review | Ahmad | A0 | `docs/setup.md` §12 names the three checks. Admin verification and enforcement pending.; 2026-12-06: main requires a pull request with 1 approving review, resolved conversations, no force pushes, and five status checks (Python checks, UI checks, Platform manifests, Image build and scan, Retrieval quality gate). Before this date no status checks were required. Admins are not enforced, so the owner can merge with --admin |
| [~] | GIT-2 | One issue per task, linked to PR | Both | all 2026-12-06: 19 issues, one per phase A0–A6 and Z0–Z11, linked from PRs. Missing: A7–A11, Z12, Z13. Z9–Z11 are still open although their PRs are merged; 2026-12-06 (later): issues #64 to #69 added for A7 to A10 (closed, linked to PRs #41 to #45), A11 and Z12 (open). Z13 was not done, so it has no issue |
| [~] | GIT-3 | Conventional commits | Both | all 2026-12-06: 347 commits on main; 26 use `merge:`, `data(...)` or `wip(...)` instead of a standard type. The rest follow Conventional Commits |
| [x] | GIT-4 | Deliberate merge conflict resolved in a PR | Both | A10, Z11 | 2026-12-06: PRs #58 and #59 edited the same sentence in docs/decisions.md; #58 merged first, #59 showed CONFLICTING, and the conflict was resolved in the branch and merged (SS-2). Rehearsal by Zain alone. Then the real exercise with Ahmad: Zain's PR #61 merged first, Ahmad's PR #63 showed the conflict banner (screenshot from Ahmad), he resolved it in his branch with a merge commit and Zain merged it |
| [x] | GIT-5 | Repo layout per Guide §4.1 | Both | baseline 2026-12-06: top level has `services/`, `libs/`, `jobs/`, `k8s/`, `ci/`, `eval/`, `docs/`, `config/`, `Jenkinsfile`, `docker-compose.yml` |
| [x] | LOC-1 | Local K8s enforcing NetworkPolicy (minikube + Calico) | Ahmad | A0 | Dedicated Minikube/Calico commands in `docs/setup.md` §6. Live proof pending on a suitable host.; 2026-12-06: minikube profile idea-validator with Calico enforces the policies (`netpol-test-20261206.txt`). |
| [x] | LOC-2 | docker-compose.yml for dev | Ahmad | A0 | Root Compose validates. Six isolated integration tests and Postgres/Redis persistence passed. |
| [x] | LOC-3 | .env.example | Both | baseline 2026-12-06: `.env.example` names only, grouped by service |
| [~] | LOC-4 | README starts the system with a short command list | Both | A10, Z12 2026-12-06: README "Quick start" has the clone, Compose and Kubernetes commands. Not yet tested on a fresh copy (Ahmad) |
| [x] | DOCK-1 | One image per module, ≥ 6 images | Both | Z1, A1 | Fourteen Dockerfiles discovered. See A1 PR for the hosted build matrix.; 2026-12-06: Sixteen images published to GHCR, all public. |
| [x] | DOCK-2 | Multi-stage, non-root, pinned, .dockerignore | Both | Z1, A1 | All seven A1 Dockerfiles checked for pinned multi-stage images and non-root users. See A1 PR for builds.; 2026-12-06: hosted CI builds each image; multi-stage, pinned, non-root (Build and scan jobs) |
| [x] | DOCK-3 | Tagged by commit SHA | Ahmad | A0, A10 | Dev pins for the seven A1 images are in `k8s/overlays/dev/a1/`. Publication is pending.; 2026-12-06: Release images tagged with the commit SHA (417d2cb on the cluster). |
| [x] | DOCK-4 | Scanned in CI | Ahmad | A0 | Pinned Trivy checks CRITICAL findings in the PR matrix. See A0 PR for hosted results.; 2026-12-06: Trivy scan in every PR's image matrix (Build and scan jobs, 14 images) |
| [x] | CI-1 | Lint + type checks | Ahmad | A0 | Ruff and mypy pass locally. GitHub enforcement is pending.; 2026-12-06: Ruff and mypy run in the required Python checks |
| [x] | CI-2 | Unit tests incl. verdict engine | Ahmad | A0 | Default pytest: 1,801 passed locally. Enforcement tracked under GIT-1. |
| [x] | CI-3 | UI component tests | Ahmad | A9 | A9 UI component, runtime config and build checks. |
| [x] | CI-4 | Retrieval quality gate | Ahmad | A5 2026-12-06: gate job in `pr-checks.yml` with baseline `eval/retrieval/baseline.json` (judged by ChatGPT, reviewed by Zain; not judged independently by two people) |
| [x] | CI-5 | Docker build + image scan | Ahmad | A0 | Image discovery and workflow lint pass locally. See A0 PR for hosted results.; 2026-12-06: separate build and scan jobs per image on every PR |
| [x] | CI-6 | K8s manifest validation | Ahmad | A0 | Strict kubeconform: 39 valid. Invalid Service fixture rejected. |
| [~] | JEN-1 | Jenkinsfile: checkout, build+tag SHA, push, deploy, smoke, nightly eval vs baseline | Ahmad | A10; 2026-12-06: live release build #2 passed (build, scan, push 15 images, deploy, TLS smoke): `docs/evidence/jenkins-release-417d2cb.log`; nightly evaluation stage not run in Jenkins; 2026-12-06: stage and cron trigger exist in the Jenkinsfile; a live Jenkins release ran (build #2); the nightly evaluation was run by hand with the same command on the cluster; it has not run from the timer; 2026-12-07: the nightly command ran by hand on the cluster with the tuned scorer: 40 ideas, 4 h 37 min, gate exit 1 (errors 2 vs 0; cited 0.85 vs 0.93), `eval/results/eval-nightly-tuned-417d2cb.json` |
| [~] | JEN-2 | Failure stops pipeline, nothing deployed | Ahmad | A10 | 2026-12-06: the failure path restores the previous workload (unit tests and the intended failing rehearsals SS-4); no live failing release was recorded |
| [x] | JEN-3 | Jenkins in container; kubeconfig as credential | Ahmad | A0 | Tooling image builds. Jenkins Secret file and live connectivity check pending on delivery host.; 2026-12-06: ran in a container with the kubeconfig as a credential |
| [~] | JEN-4 | SCM polling or tunnel | Ahmad | A0 | `Jenkinsfile` declares pollSCM. Live poll evidence pending. |
| [x] | K8S-1 | Deployments + Services for all modules | Both | Z1, A1 | Fourteen service Deployments and Services render. A1 overlay passed strict schema checks. Full S2 is pending.; 2026-12-06: Every module has a Deployment and Service; `kubectl get pods -n idea-validator` shows all Running. |
| [x] | K8S-2 | StatefulSet/PVC for Postgres, Redis, vector store | Ahmad | A0, A4 | Dev store PVCs render and pass schema. Live binding and restart proof pending.; 2026-12-06: Postgres and Redis pods deleted; counts, user-id digest and 138 Redis keys identical after restart (K8S-2-live-restart-persistence.png). They are Deployments with PVCs, not StatefulSets |
| [x] | K8S-3 | CronJobs (scouts, ingestion) + Jobs (eval, model import) | Both | A3, A4, Z9, Z10 | A4 seed and publishing Scout Jobs pass strict schema. Live Calico remains pending.; Z11: model-import Job, eval Job and drift CronJob ran on minikube (`docs/evidence/cluster-z11.md`; eval and drift only without real M2/M6); scouts and ingestion A3, A4; 2026-12-06: Five CronJobs (scout-github, scout-hn, scout-yc, analyst-recompute, drift-report); model-import and eval Jobs ran on the cluster. |
| [x] | K8S-4 | ConfigMaps (weights, thresholds, budgets, rubrics) + Secrets | Both | Z2, Z3, A0 | Z2/Z3 ConfigMaps plus A0 Secret helper and references. Live provisioning pending.; 2026-12-06: ConfigMaps for weights, thresholds, budgets and rubrics; Secrets api-keys, db, jwt, redis and the TLS secret |
| [x] | K8S-5 | Probes everywhere; requests/limits from measurements | Both | Z11, A10 | A1 declares probes and initial requests/limits for all seven services. Live measurements are later-phase work.; Z11: scorer pod sized from measurements (`docs/evidence/resources.md`); every other workload still needs real load; 2026-12-06: Probes on every pod; requests and limits from `docs/evidence/resources.md` (measured on the cluster). |
| [x] | K8S-6 | HPA on gateway | Ahmad | A8, A10 | A8 Gateway HPA renders and passes strict validation. Live scaling pending.; 2026-12-06: HPA `gateway` exists on the cluster (cpu target 70%). Scaling under load was not measured. |
| [x] | K8S-7 | NetworkPolicy default-deny; only M5 egress; ui → api only | Ahmad | A0, A2 | A0 default deny and A2 Tools-only HTTPS exception validated structurally. Live check pending.; 2026-12-06: Default-deny, DNS, backend, ui-to-gateway and Tools-only internet egress policies on the cluster; test in K8S-10. |
| [x] | K8S-8 | RollingUpdate maxUnavailable 0; rollback demonstrated | Ahmad | A10 | 2026-12-06: Strategy maxUnavailable 0 on the module Deployments (single-replica Tools rounds to 0); rollback shown in SS-6. |
| [x] | K8S-9 | Ingress single entry | Ahmad | A0 | A1 provides both backends and matching tiers. Compose checked the packaged UI proxy. The cluster Ingress check is pending.; 2026-12-06: TLS Ingress served the UI and API during the Jenkins smoke test; 2026-12-06: two accounts over the TLS ingress, owner-scoped (K8S-9-live-tls-two-accounts.png) |
| [x] | K8S-10 | NetworkPolicy test (fail from non-M5, works from M5) | Ahmad | A2, A10 | Context-checked scripts/netpol_test.sh added. Pending a dedicated Calico host.; 2026-12-06: `scripts/netpol_test.sh` run on Calico: Tools reaches the approved endpoint (HTTP 200); KB gets DNS but outbound HTTPS is denied (`docs/evidence/netpol-test-20261206.txt`). |
| [~] | K8S-11 | Non-root, pinned image on every workload | Both | all | Z1: Zain's 7 (`test_packaging.py::test_manifest_workload_standards`); other workloads pending |
| [x] | K8S-12 | Traces to stdout + trace volume; metrics; dashboard | Zain | Z3 | Z0 stdout JSON lines; Z3 PVC `traces`, metrics, `/summary`; dashboard page A9; 2026-12-06: traces PVC, stdout JSON lines, /summary and the Operations page (SS-14, SS-15) |

## Submission

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | SUB-1 | Repo link with code, Dockerfiles, workflows, Jenkinsfile, k8s/, FT data/scripts, rubrics, eval sets, README | Both | Z12, A11 | A11 links repository and tracked report artifacts. Final integrated stack pending.; 2026-12-06: repository is public with code, Dockerfiles, workflows, Jenkinsfile, k8s/, fine-tuning data and scripts, rubrics, evaluation sets and README |
| [x] | SUB-2 | Report PDF ≤ 10 pages with sections a–h | Both | Z12, A11 | report.pdf, sections a–h, within 10 pages; the cluster items listed in section h are open.; 2026-12-06: docs/report/report.pdf, sections a to h in 10 pages, then 8 pages of screenshots |
| [x] | SUB-3 | Screenshots SS-1..18 with captions | Both | Z11, A10 | captions.md: SS-1–18 present; some are rendered transcripts or tables, labelled as such.; 2026-12-06: `docs/report/screenshots.pdf` (8 pages), appended to the 10-page report body (`report-body.pdf`) to make `docs/report/report.pdf`, 18 pages, the one file to submit: SS-1 to SS-18 as real captures with one-line captions, plus three extras |
| [x] | SUB-4 | AI-usage log + ≥ 3 ADRs | Both | all | AI usage log and six ADRs are tracked. |
| [x] | SUB-5 | Signed contribution table matching git history | Both | Z12, A11 | A11 working Git/PR snapshot. Both signatures and member entries pending.; 2026-12-06: counts refreshed at 85a2bc7; both signatures entered (Ahmad confirmed to Zain); Ahmad has no submitted GitHub reviews |

## Anti-requirements (verify none happen)

| Done | ID | Requirement | Owner | Phase | Evidence |
|:----:|----|-------------|-------|-------|----------|
| [x] | AVOID-1 | No unbounded prompt/retries/rounds/spend | Zain | Z7, Z8 | Z8: ≤ 3 rounds, shared budget, bounded M8 prompts (`test_discover.py`, `test_z8_bounds.py`) |
| [x] | AVOID-2 | Verdict cache key includes profile + rubric version | Zain | Z0, Z7 | Z0 key; Z7 use and no caching of degraded results (`test_cache.py`, `test_edge_cases.py`) |
| [x] | AVOID-3 | Model never decides/adjusts verdict | Zain | Z2, Z7 | Z2; Z7: `test_verdict_guard.py` |
| [x] | AVOID-4 | No score/claim without evidence id; competitors from KB only | Zain | Z5 | Z8: ids M8 was not shown or M6 does not have are removed (`test_agents.py`, `test_discover.py`) |
| [x] | AVOID-5 | No model/scout calls from browser; no localhost in images | Both | A9, all | 2026-12-06: The UI calls only the Gateway through relative paths (`services/ui/src/api.ts`); the only 127.0.0.1 in Dockerfiles is each container's own HEALTHCHECK; `test_package_has_no_localhost` guards the code. |
| [x] | AVOID-6 | Retrieval tested by metrics; chunks keep card id | Ahmad | A4, A5 2026-12-06: gate job in `pr-checks.yml` with baseline `eval/retrieval/baseline.json` (judged by ChatGPT, reviewed by Zain; not judged independently by two people) |
| [x] | AVOID-7 | No renamed copies; ideas respect hours | Zain | Z8 | `services/orchestrator/tests/unit/test_discover.py` (renamed copy, hours) |
| [x] | AVOID-8 | Thin end-to-end on K8s early (walking skeleton) | Both | Z1, A0, A1 | A1 Compose smoke reached real M3/M11 and returned a schema-valid card. Full Calico S2 is pending.; 2026-12-06: walking skeleton early (Z1, A1), now the full system on the cluster |

## Screenshots (SUB-3)

Tracked in [`evidence/screenshots/captions.md`](evidence/screenshots/captions.md).
