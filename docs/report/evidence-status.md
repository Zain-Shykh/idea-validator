# Submission evidence status

Platform evidence includes hosted CI and local Jenkins rehearsals. Live Calico acceptance has a separate gate.

| Item | Observed or remaining evidence |
|---|---|
| SS-1 | GitHub returned `protected: true` for `main`. `gh pr checks 41 --required` reported no required checks. Detailed classic branch rules returned HTTP 403 with the current token. Required-check evidence is incomplete. |
| SS-2 | Two report edits conflicted on the same line in `evidence-status.md`. Merge commit `9ccb601` includes both parents and the resolved wording, with no unmerged paths. The A11 PR carries that commit. |
| SS-3 | The initial A10 hosted run failed one delivery test. The corrected final SHA passed all checks. |
| SS-4 | Disposable Jenkins runs #5 and #6 succeeded and failed intentionally on A10’s final SHA. The failed run skipped publication and deployment. |
| SS-5–7 | Captured 2026-12-05 on the `idea-validator` minikube profile (Calico) with images built from the submission branch; rendered terminal output. |
| SS-8–9 | Profile and Discover screenshots are already in A9. |
| SS-10–16 | Captured 2026-12-05 from the local app (services run as host processes, scorer-lora on llama.cpp, gemini-3.1-flash-lite). SS-14 and SS-16 are tables rendered from the trace and drift APIs. |
| SS-18 | A rendered table of the Z9 comparison. |
| SS-17 | A rerun of the frozen A5 score command exactly matched the checked-in provisional comparison. |
| Contribution sign-off | Both members need to confirm the history, enter roll numbers and hours, and sign. |
| Final report | Ahmad’s report sections and shared drafts are rendered. Sections a, c, e and f and the final integrated PDF remain pending. |

## Closeout snapshot

GitHub Actions reported success for the exact heads below. All six PRs were
open drafts. No parent had merged, so the submitted bases stayed in place.
The completed check counts describe the hosted run results.

| PR | Base | Checked head | Passed | Review evidence |
|---|---|---|---:|---|
| #41 A7 | `main` | [`21dec01`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46430459550) | 18 | Review required. Zain requested. |
| #42 A8 | A7 | [`3c3272b`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46439818704) | 18 | No submitted review or outstanding request. |
| #43 A9 | A8 | [`1d396b4`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46440302614) | 19 | No submitted review or outstanding request. |
| #44 Z9 | `main` | [`6944d91`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46469186585) | 18 | Review required. No submitted review or outstanding request. |
| #45 A10 | A9 | [`56f7247`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46485881072) | 19 | No submitted review or outstanding request. |
| #46 A11 before this audit | A10 | [`4496b1c`](https://github.com/Zain-Shykh/idea-validator/actions/runs/46488113950) | 19 | No submitted review or outstanding request. |

The classic branch-protection endpoint returned HTTP 403. The CLI reported
no required checks for any of #41–#46. Required status-check names and
enforcement are **unconfirmed**. The observed review requirement on #41
and #44 is separate from this uncertainty.

### Remaining owners and inputs

| Owner | Required input or observed status |
|---|---|
| Zain, repository administrator | Confirm required check settings for `main` and decide when to review, ready, and merge the stack. A read-only trial merge of A11 `4496b1c` and Z9 `6944d91` found conflicts in `docs/ai-usage-log.md` and `docs/architecture/deviations.md`. Preserve both histories during integration. |
| Zain, report and screenshots | Supply final sections a, c, e and f and captures SS-10–16 and SS-18. The [Z9 preliminary evaluation](https://github.com/Zain-Shykh/idea-validator/blob/6944d91c95b55d1ac54fafc1d81684ef4094353d/eval/results/finetune-local-preliminary.md) is available as preliminary evidence. It lacks human-checked labels, a successful hosted comparison and the accepted explanation of the failure case. The [Z11 measurements](https://github.com/Zain-Shykh/idea-validator/blob/a015d9cfe9290ea50148091a8f59610398b4c4a1/docs/evidence/resources.md) apply to the scorer on a stand-in load, with no integrated A-stack resource results. |
| Zain, Z10 owner | Integrate `k8s/base/eval-job.yaml` and `jobs/evaluation/Dockerfile` from the Z10/Z11 drafts once compatible. A deployable evaluation image on an accepted revision remains unverified. Update `jobs/evaluation/run_eval.py` to use registered A7 UUIDs and saved profiles instead of synthetic `u_eval_…` identities. Approve and record `eval/results/baseline.json` from the real labelled evaluation. |
| Ahmad and Zain | Zain's `eval/labelled/labels_zain.csv` is present on the Z10 draft. Ahmad's independently supplied `eval/labelled/labels_ahmad.csv` and their adjudicated `eval/labelled/resolved.csv` are missing. For A5, both need to supply independent relevance judgments and approve the baseline. Both must provide their own signature, roll number, and approximate hours before final assembly. |
| Authorized Calico operator, with Ahmad and Zain | Verify A7 init migration, trusted Profile access, frontend denial, public route isolation, restart persistence and cache behavior. Then verify A8 TLS ingress, two accounts, workflow, SSE resume, and cross-owner denial. Then verify A10 scoped publication/release, bad rollout and undo, policy enforcement, HPA CPU scaling, and `kubectl top` measurements. These supply live SS-5–7. This executor still has no context, two CPUs, and less than 1 GiB free. |
