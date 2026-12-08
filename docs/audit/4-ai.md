# Audit 4: AI core (M9, M10, M10t, M11, VE, FT, AO/M13, EVAL, AVOID)

Read-only. Submitted state = b521cb5; HEAD = f3cf9de. Findings apply to both unless the row says otherwise.
Not run: tests, builds, inference, evaluation. "MET" for tests means the test code was read, not executed.
Paths: V=services/verdict/src/verdict, S=services/scorer/src/scorer, VA=services/validators/src/validators, O=services/orchestrator/src/orchestrator.

| ID | Verdict | Sev | Evidence / gap |
|----|---------|-----|----------------|
| M9-1 | MET | | VA/scorers/__init__.py: four scorers, six dimensions. Note, declared D-010: model calls serialised (VA/settings.py:20, concurrency 1) |
| M9-2 | MET | | Rubric per dimension, feature schema per scorer. Shared prompt and shared DimensionScore output (declared D-012) |
| M9-3 | MET | | VA/services/features.py + M10 call in VA/services/engine.py |
| M9-4 | MET | | engine.py keeps only ids that were sent, else abstains; S/services/scoring.py `_grounded` |
| M10-1 | MET | | dev overlay includes k8s-lora component (also at b521cb5); live scorer env SCORER_MODEL_ID=scorer-lora@v1 |
| M10-2 | MET | | S/api/routes.py POST /score; probes in k8s/base/scorer.yaml |
| M10-3 | MET | | scoring.py: one repair retry, hosted fallback, logged and counted; nightly-tuned run (post-submission) shows scorer-hosted used on 9 ideas. At submission report says cluster fallback only abstained (no hosted model configured) |
| M10-4 | PARTIAL | High | "Comparison of base, fine-tuned and hosted models" exists, but the reference labels are not human (see FT-3) and the hosted model is not the app's fallback alias |
| M10-5 | MET | | no gguf/safetensors in git; requests from measurements (D-025, docs/evidence/resources.md) |
| M10t-1 | MET | | jobs/finetune data, scripts, README commands. Note: comparison runners "temporary, not committed" (finetune-comparison.md) |
| M10t-2 | PARTIAL | High | = FT rows below |
| M11-1 | MET | | V/engine.py pure code |
| M11-2 | MET | | no clock/random; test_properties.py, test_edge_cases.py:302 |
| M11-3 | MET | | config/verdict.yaml; configmap verdict-config live in cluster |
| M11-4 | MET | | tests/unit: gates, edges, sensitivity, what-if, worked example |
| M11-5 | MET | | V/api/routes.py |
| VE-1 | MET | | only V/engine.py sets a label; model wording only appended to change text |
| VE-2 | PARTIAL | Med | "Six dimensions, each scored 0-5 ... with evidence ids". An abstained dimension is counted as 0 in the weighted score (V/engine.py:44-46), so a verdict can rest on an unevidenced 0 |
| VE-3 | MET | | rubrics/*.yaml anchors 0-5 and one example per level |
| VE-4a | MET | | engine.py check_gates, min 3 sources / 2 platforms. Complaint search per site only at HEAD |
| VE-4b | DRIFT | Low | "effort fits the student's available hours". Code requires effort <= 0.8 x hours (verdict.yaml effort_margin; engine.py check_gates). Not in deviations.md (report mentions margin) |
| VE-4c | PARTIAL | Med | "No legal or safety blocker". Only 4 keyword rules (features.py BLOCKER_RULES), each needs a matching KB card; none for cheating, fraudulent fixed returns, face-identification stalking. Only 2 of 40 ideas got a blocker in every recorded run (10 human NO-GO) |
| VE-4d | PARTIAL | Med | "No existing product with the same core features". Proxy is embedding similarity >= 0.9 plus word match (competition.py `_duplicate`, settings.py:38); zero duplicate candidates in any of 5 x 40 runs; UAT-11 best product match 0.76. Gate effectively inert (declared in part, D-012) |
| VE-5/6 | MET | | verdict.yaml presets equal the table, validated to sum 100 |
| VE-7/8/9 | MET | | classify(), floor on five dimensions, weakest named |
| VE-10 | MET | | 70/50/1.5 |
| VE-11 | MET | | formula and order in confidence()/_evaluate |
| VE-12 | MET | | apply_challenge; O/services/validate.py:858 skeptic then critic, only supported reach M11 |
| VE-13 | MET | | 12 weight + 2 score runs, proportional redistribution. Gate/abstain verdicts get 0 runs and show STABLE |
| VE-14 | PARTIAL | Low | "finds the smallest change that changes the verdict (to GO)". Only single-dimension raises up to +2; ranks stable before smallest; no hours/scope/evidence changes. Apply creates new version and re-runs (revise.py:383) |
| VE-15 | MET | | order as written |
| VE-16 | MET | | test_worked_example.py (70.5, 69.9 flip), test_whatif.py (73.5, 73.07) |
| FT-1 | PARTIAL | Med | "cheaper, faster, more consistent". Tuned p50 39.8 s vs hosted 1.3 s; consistency not measured; MAE 0.85 loses to constant guess 0.79 (within-1 81% vs 87%). Latency declared D-009 |
| FT-2 | PARTIAL | Low | ">=300 ... all six dimensions and all score levels". 402 rows (393 after 9 rejects, still in all.jsonl), all six and all levels overall. Per dimension thin: demand_pain 27 rows only levels 0-2, competition only 3-5, no demand_pain test row |
| FT-3 | NOT MET | High | "check >=60 by hand and fix them". Labels proposed by AI (claude-sonnet-5-5), approved unchanged in chat, Ahmad's approval relayed, entered by Claude (data/approval.json). 62 rows. Report line "29 corrected by the checker" reads as human correction. D-033 marked "closed", still not hand-checking |
| FT-4 | MET | | split by idea 68/8/15; 40 labelled ideas excluded; labelled_sha256 matches ideas.jsonl |
| FT-5 | MET | | messages JSONL |
| FT-6 | MET | | Colab T4 QLoRA r16, settings and log committed |
| FT-7 | MET | | merged GGUF, release, own container, served by dev overlay; D-034 resolved. Base manifests alone still serve scorer-base@v1 |
| FT-8 | PARTIAL | High | "on the hand-checked test examples". Table has all metrics and a did-not-help case, but test labels are AI-proposed; 5 of 6 dimensions; hosted model overridden |
| AO-1 | PARTIAL | Low | "replay command re-runs a stored run". Validate runs only, not Discover parent (declared D-022); M11 re-decides |
| AO-2 | PARTIAL | Low | Enforced in orchestrator and tools, but tools applies the minimum workflow caps to every run (tools/state.py:92-100; declared D-028) |
| AO-3 | MET | | versions on verdicts; check_registry.py in CI |
| AO-4 | PARTIAL | Med | "Runs ... nightly from Jenkins ... injection resisted". Timer never fired (report); stage code only. injection_cases = 0 in every report, so injection resistance never measured by the harness. Latest tuned run fails its own gate (errors 2 vs 0, evidence_cited_ratio 0.848 vs 0.929; that log is post-submission) |
| AO-5 | PARTIAL | Low | "After each ingestion". Daily CronJob 04:30 or manual (drift-cronjob.yaml; declared D-023). Content complete |
| AO-6 | MET | | ui/src/Ops.tsx via gateway /api/ops/summary |
| AO-7 | MET | | eval/behaviour/test_failures.py covers all four cases with cassettes |
| M13-1 | MET | | POST /trace, GET /runs/{id}/trace |
| M13-2 | PARTIAL | Low | = AO-2 |
| M13-3 | MET | | registry endpoint and lock file |
| M13-4 | PARTIAL | Med | = AO-4 |
| M13-5 | PARTIAL | Low | = AO-5 |
| M13-6 | MET | | = AO-6 |
| M13-7 | PARTIAL | Low | rolls up AO-1..7 |
| EVAL-1 | PARTIAL | High | "a human verdict each ... ideally both label independently". Ideas AI-drafted; labels_zain.csv all AI-drafted then approved; only Ahmad's are independent (relayed). kappa 0.59 is human vs AI draft. resolved.csv is agreed by both (stated) |
| EVAL-2 | MET | | confusion matrices in eval/results. Quality: baseline 3/40 (7.5%), later 12.5-15%, kappa <= 0.07; always answering GO would score 19/40. No written target |
| EVAL-3 | PARTIAL | Med | "Tune ... to improve agreement". tune.py searched 2,325 sets, recommended T_go 60 ("adopt", tune-f4f0f2a.md), not adopted; rules unchanged. False GO on NO-GO reported separately (0/10 baseline; 1/10 in run 2) |
| EVAL-4 | PARTIAL | High | "before and after matrices in the report". Final values in ConfigMap, but report states there is no after-tuning matrix |
| EVAL-5 | PARTIAL | Med | ">=20 hand-written queries with expected cards". 24 queries, relevance judged by ChatGPT and reviewed by Zain, only 12 eligible; recall/MRR, baseline and CI gate present |
| AVOID-1 | MET | | debate/retry/budget bounds |
| AVOID-2 | MET | | verdict_key includes profile, rubric, engine, weights, prompts, model (D-001) |
| AVOID-3 | MET | | = VE-1 |
| AVOID-4 | MET | | code-written reasons; competitors are KB cards. Not verified: model-written what-if suggestion text appended to the change line |
| AVOID-6 | MET | | retrieval evaluated numerically (see EVAL-5 caveat) |

## HEAD vs b521cb5
- Post-submission only: complaint search per site, search planner, competition title search (UAT-11 fix, effect on the 40 ideas not measured), eval-nightly-tuned-417d2cb and eval-z13-7c02548 reports (eval-z13-f1db72e untracked).
- Latest results: z13-7c02548 agreement 0.125, kappa 0.055, 7 errors; nightly-tuned 0.15, 2 errors. Submitted latest (eval-cluster-25d431d): 0.15, 2 errors.
- eval/labelled/README.md still says there is no confusion matrix, baseline or tuned value (stale).
