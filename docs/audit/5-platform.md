# Platform audit: M14, DOCK, CI, JEN, K8S, guide tests

Submitted state: b521cb5 (main). HEAD: feat/z13-post-submission. `git diff b521cb5 HEAD` touches no workflow, Dockerfile, Jenkinsfile, k8s, ci or scripts file, so file findings apply to both. Live cluster runs HEAD/UAT images (z13-*, uat-*), release marker 417d2cb.

## Checks run (once, on HEAD)
- ruff check: pass. ruff format --check: 423 files formatted. mypy libs services: no issues, 159 files.
- pytest -q: 3 failed, 2632 passed, 28 deselected (441 s). All 3 in jobs/evaluation/tests/test_check_eval.py (test_cluster_mode_passes_the_jobs_result_on[Failed-1-1], test_every_cluster_command_uses_the_named_context[], test_the_job_mounts_the_deployed_app_config). At least one: check_eval.sh exit 2 where 0 expected. CI on main b521cb5 is green; local cause not diagnosed.
- scripts/validate_manifests.sh (kubectl kustomize + kubeconform -strict): 309 resources, 309 valid.

## Per-ID
| ID | Verdict | Sev | Evidence / requirement wording |
|---|---|---|---|
| M14-1 | PARTIAL | High | "protected main and pull requests". Protection on (PR, 1 approval, 5 checks, no force push) but enforce_admins=false. All 34 merged PRs by Zain carry no human approval (33 Copilot COMMENTED only, 1 no review); merged by admin bypass. Also GIT-1 "one review from the other member". b521cb5 |
| M14-2 | MET | | pr-checks.yml on pull_request; runs green |
| M14-3 | MET | | Jenkins build #2 SUCCESS (build, scan, push, deploy, TLS smoke), read from Jenkins volume and docs/evidence/jenkins-release-417d2cb.log |
| M14-4 | PARTIAL | Low | "one Docker image per module" / "Each module runs in its own container". 14 service Dockerfiles; M6i has none (jobs/ingestion/.gitkeep), ingestion runs in kb. D-030 describes the receiver design, not the missing image |
| M14-5 | MET | | live 17 Deployments; SS-6 rollout + rollout undo |
| M14-6 | see below | | |
| DOCK-1 | MET | | 14 service images + evaluation + model |
| DOCK-2 | MET | | all multi-stage, numeric non-root USER, digest-pinned bases, pinned deps, root .dockerignore (D-004 declared) |
| DOCK-3 | PARTIAL | Low | "Tagged by commit SHA". CI and Jenkins tag by SHA. Committed overlays a7/a8/a9 use mutable idea-validator-{profile:a7-local,gateway:a8-local,ui:a9-local}; only the Jenkins render rewrites them |
| DOCK-4 | MET | | Trivy 0.69.3, CRITICAL, exit 1, every source image (model image excluded, no source to build) |
| CI-1 | MET | | ruff, mypy, eslint, tsc |
| CI-2 | MET | | pytest -q incl. services/verdict |
| CI-3 | MET | | npm test: components.test.tsx, api.test.ts |
| CI-4 | MET | | seeds snapshot, 24 queries, gate.py fails on drop > 0.02 recall@5/MRR (uses --lenient, AI labels file; quality of labels is M6 scope) |
| CI-5 | MET | | matrix build + scan, aggregated "Image build and scan" |
| CI-6 | MET | | validate_manifests.sh, kubeconform -strict |
| CI required | MET | | required contexts: Python checks, UI checks, Platform manifests, Image build and scan, Retrieval quality gate |
| JEN-1 | PARTIAL | Med | "...smoke test, and (nightly) full evaluation compared with the stored baseline". Stages exist; release ran green once. Nightly stage never executed by Jenkins (builds #1,#2 only; container Exited 2 days). Run by hand instead; exit 1 vs baseline. b521cb5 itself never delivered by Jenkins (marker 417d2cb) |
| JEN-2 | MET | | build #1 failed in Deploy (KeyError A10_SMOKE_URL, before apply); later stage skipped; release.py restores on failed apply/smoke |
| JEN-3 | MET | | ci/jenkins/Dockerfile, container + docker socket, kubeconfig file credential; none in repo |
| JEN-4 | PARTIAL | Low | "Trigger via SCM polling ... or a tunnel". pollSCM declared; both builds started manually by user, no polled build ever |
| K8S-1 | MET | | Deployments + Services for all (B-002, B-003 declared) |
| K8S-2 | MET | | PVCs postgres-data, redis-data, models, traces; pgvector in postgres (B-001 declared) |
| K8S-3 | MET | | CronJobs scout-hn/github/yc, analyst-recompute, drift; model-import Job; eval Job applied by script (D-023 declared). Ingestion inside scout CronJobs (D-030) |
| K8S-4 | MET | | ConfigMaps verdict-config, budgets, rubrics, prompts; Secrets api-keys, db, jwt, redis, TLS |
| K8S-5 | PARTIAL | Low | "requests/limits from measurements". resources.md real measurements, but most services keep uniform 50m/128Mi, 500m/384Mi plan values; Jobs/CronJobs and tuned model not measured |
| K8S-6 | MET | | HPA gateway live 1-4, cpu 18%/70%. Only in overlays a8+ (see note) |
| K8S-7 | MET | | default-deny ingress+egress, DNS, backend-to-backend, tools-only 443 internet, ui egress gateway only |
| K8S-8 | PARTIAL | Low | "RollingUpdate, maxUnavailable 0". Services OK except tools = Recreate (stores Recreate declared D-026; tools singleton only hinted in D-028). Rollback demonstrated SS-6 |
| K8S-9 | MET | | single Ingress idea-validator.local /api and / with TLS |
| K8S-10 | MET | | netpol-test-20261206.txt: tools 200, kb denied after DNS; SS-7 |
| K8S-11 | PARTIAL | Low | "non-root, pinned image, probes, requests/limits". All non-root, limits; all Deployments probed. *-local tags not pinned (as DOCK-3). Jobs have no probes (normal) |
| K8S-12 | MET | | JSON lines stdout, traces PVC on agentops, /metrics (libs/common/service.py), dashboard (SS-15), cost per verdict (D-002 declared) |
| TEST: verdict engine unit tests | MET | | gates, scoring edges, sensitivity, whatif, worked example |
| TEST: UI component tests | MET | | services/ui/tests |
| TEST: retrieval gate | MET | | see CI-4 |
| TEST: behaviour with recorded replies (invalid JSON, tool timeout, empty source, poisoned page) | PARTIAL | Low | "Record model responses once and replay them". All 4 cases in eval/behaviour/test_failures.py; only some cassettes are real recordings (scorer_base, some critic); discover/orchestrator/validators ones are "recorded-by-hand"/fake |
| TEST: suite passes | PARTIAL | Low | 3 local failures above (HEAD); CI green on b521cb5 |

## Notes outside strict IDs
- README / setup quickstart applies k8s/overlays/dev: GATEWAY_DEMO_MODE and PROFILE_DEMO_MODE true, no HPA, older pinned tags. Full system is a7-a10 (needs local images or Jenkins). Affects SUB-1 "README that lets someone else start the system". Med. b521cb5.
- SS-4 caption says "deliberately failed" run; screenshot shows #1/#2 and #1 was an accidental KeyError failure. Low (SUB-3).
- docs/evidence/jenkins-release-417d2cb.log is cited; present locally but matches .gitignore *.log and `git log --all` shows no commit: markers cannot open it. Med.
- Live (HEAD images): analyst readiness failed 4635 times over 31 h; some analyst-recompute and scout Jobs Failed. Observation only.
