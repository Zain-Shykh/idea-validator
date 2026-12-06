# Screenshots and Captions (SUB-3)

Save files in this folder as `SS-<n>-<slug>.png`. Each needs a **one-line caption**.

| ID | Required screenshot | Owner | File | Caption | Done |
|----|--------------------|-------|------|---------|------|
| SS-1 | Protected `main` and a PR with required checks | Ahmad | [SS-1-a11-protection.png](SS-1-a11-protection.png) | Rendered transcript: GitHub API reports protected main; the required-check query reports no checks for PR #41. Live: [branches page](SS-1-live-branches.png) (shield on `main`, 20/20 checks) and [PR #52 checks](SS-1-live-pr-checks.png). The branch-rule settings page needs a login and is not captured. | [~] |
| SS-2 | The merge-conflict PR | Both | [SS-2-a11-merge-conflict.png](SS-2-a11-merge-conflict.png) | Rendered transcript of a conflict between two of Ahmad's A11 branches and its merge commit `9ccb601`. A real screen capture and the two-member conflict are pending. | [~] |
| SS-3 | A green and a failing GitHub Actions run | Ahmad | [SS-3-a11-actions.png](SS-3-a11-actions.png) | Rendered transcript of GitHub CLI output for the failing and corrected A10 runs. A real screen capture is pending. Live: [failing run](SS-3-live-actions-failing.png) (PR #49, Python checks failed) and [green run](SS-3-live-actions-green.png) (merge of #51). | [~] |
| SS-4 | A green and a failing Jenkins run | Ahmad | [SS-4-a10-rehearsals.png](SS-4-a10-rehearsals.png) | Disposable Jenkins shows successful and deliberately failed A10 rehearsals. Live: [Jenkins build history](SS-4-live-jenkins-builds.png), build #1 failed in deploy (job parameters missing) and #2 passed (build, scan, push, deploy, TLS smoke). | [x] |
| SS-5 | All pods running | Ahmad | [SS-5](SS-5-all-pods.png) | Rendered terminal output: every deployment Ready on the Calico minikube profile, with ingress, autoscaler and volumes. Live: [terminal capture](SS-5-live-all-pods.png) of the release deployed by Jenkins: all pods Running, every deployment ready, the gateway autoscaler and the TLS ingress (ports 80, 443). | [x] |
| SS-6 | A rollout and a rollback | Ahmad | [SS-6](SS-6-rollout-rollback.png) | Rendered terminal output: a rollout to a missing image keeps the old verdict pods serving, then `rollout undo` restores it. Live: [terminal capture](SS-6-live-rollout-rollback.png) of a bad image (ErrImagePull, old pods keep serving), `rollout undo` and a successful rollout. | [x] |
| SS-7 | The NetworkPolicy test | Ahmad | [SS-7](SS-7-networkpolicy.png) | Rendered terminal output: Tools reaches the approved endpoint; the knowledge-base pod resolves the name but is denied outbound HTTPS. Live: [terminal capture](SS-7-live-networkpolicy.png) of `scripts/netpol_test.sh`: tools reaches the endpoint (HTTP 200), kb is denied. | [x] |
| SS-8 | UI: profile | Ahmad | [SS-8-a9-profile.png](SS-8-a9-profile.png) | Chromium shows an editable versioned student profile from a deterministic Gateway response. | [x] |
| SS-9 | UI: Discover results | Ahmad | [SS-9-a9-discover.png](SS-9-a9-discover.png) | Chromium renders ranked Discover, run spend, and the six M11 dimensions from fixture data. | [x] |
| SS-10 | UI: verdict card | Zain | [SS-10](SS-10-verdict-card.png) | The verdict card in the running app: PIVOT with gates, scores, weights and cited evidence. | [x] |
| SS-11 | UI: challenge | Zain | [SS-11](SS-11-challenge.png) | Challenging demand pain removed the claim because its cited evidence did not support it, and the verdict was recomputed. | [x] |
| SS-12 | UI: what-if version 2 | Zain | [proposals](SS-12-whatif-proposals.png), [result](SS-12-whatif-v2.png) | "What would make this GO?" proposals, and the new idea version after applying one (66/100, BORDERLINE). | [x] |
| SS-13 | UI: INSUFFICIENT EVIDENCE card | Zain | [SS-13](SS-13-insufficient-evidence.png) | INSUFFICIENT EVIDENCE: no independent complaint source was found, and the card says what is missing. | [x] |
| SS-14 | A trace | Zain | [SS-14](SS-14-trace.png) | Trace of one Validate run, rendered as a table from M13's trace API (first 60 calls). Live: [raw trace in a browser](SS-14-live-trace-raw.png), the start of the 133 records of one Validate run from `GET /runs/{run_id}/trace`. | [x] |
| SS-15 | The dashboard | Zain | [SS-15](SS-15-dashboard.png) | The Operations dashboard: runs, cost per verdict, cache hits, fallbacks, approvals, blocked injections and latency per agent. | [x] |
| SS-16 | A drift report | Zain | [SS-16](SS-16-drift-report.png) | The drift report, rendered as a table from M13's drift API. Live: [raw drift report in a browser](SS-16-live-drift-raw.png) from `GET /drift/latest` (8,712 cards; verdict-mix drift needs at least 10 verdicts per window, so it is null). | [x] |
| SS-17 | The retrieval result | Ahmad | [SS-17-a11-retrieval.png](SS-17-a11-retrieval.png) | Rendered summary of the frozen-corpus rerun of the provisional four-method A5 result. A real screen capture is pending. Live: [GitHub-rendered result](SS-17-live-retrieval.png). | [~] |
| SS-18 | The fine-tuning comparison | Zain | [SS-18-z9-comparison.png](SS-18-z9-comparison.png) | Rendered table of the base, tuned and hosted comparison on 62 approved test rows. A real screen capture is pending. Live: [GitHub-rendered comparison](SS-18-live-comparison.png). | [~] |

## Live UI walk-through on the cluster (2026-12-06)

Real browser captures of the UI served by the minikube cluster (`kubectl port-forward svc/ui`), a throwaway test account, `gemini-3.1-flash-lite` for every alias, and the base scorer. They are extra evidence for the user requirements; they do not replace SS-1..18.

| Req | Capture | What it shows |
|-----|---------|---------------|
| U1 | [U1-live-profile-saved.png](U1-live-profile-saved.png) | New account, profile saved ("Saved as version 1."). |
| U2 | [U2-live-discovered-ideas.png](U2-live-discovered-ideas.png) | Ideas found by a Discover run, each with its verdict (one PIVOT; two still awaiting a verdict because that run failed under KB overload, see below). The ranked result screen was not captured: the page lost it on reload. |
| U3 | [U3-live-agents-running.png](U3-live-agents-running.png) | A Validate run in progress: current agent, tool calls, spend, pages, tokens and steps. |
| U6, U10 | [U6-live-verdict-card.png](U6-live-verdict-card.png) | Verdict card: INSUFFICIENT EVIDENCE, the missing platform, gates, six scores with evidence links. |
| U7 | [proposals](U7-live-what-would-make-go.png), [PIVOT card](U7-live-pivot-version.png), [applied, version 2](U7-live-applied-version-2.png) | PIVOT 67/100 ("learning +1 -> GO"), three proposals, one applied, version 2 is GO 82.5/100, stable. |
| U8 | [U8-live-challenge.png](U8-live-challenge.png) | Challenging "competition": the critic removed the claim because the cited evidence did not support it; the verdict was recomputed (version 2). |
| U9 | [U9-live-history-compare.png](U9-live-history-compare.png) | History with versions (v1 initial, v2 challenge) and the six-dimension comparison of two ideas. |

Not captured live: U4 (a deep search above its cap never occurred; the deep search ran within budget, 12 of 20 pages) and U5 (the intake agent asked no question for these ideas). Both stay covered by the unit and behaviour tests named in the checklist.

Observed while capturing: the browser's live event stream stalled twice through the port-forward and had to be reloaded, the login expired after about an hour, a Discover run failed with `KB_UNAVAILABLE` while the KB was at its 3-CPU limit (two ideas validated at once plus the 15-minute recompute Job), and `match_niches` timed out once on a cold start. A retry with one idea completed.

| Req | Capture | What it shows |
|-----|---------|---------------|
| K8S-2 | [K8S-2-live-restart-persistence.png](K8S-2-live-restart-persistence.png) | Rendered terminal transcript: the Postgres and Redis pods were deleted and restarted from their PVCs; row counts (51 users, 55 ideas, 57 versions, 50 verdicts, 60 runs), the digest of user ids and the 138 Redis keys are identical before and after. Postgres and Redis are Deployments with a PVC each, not StatefulSets. |
| K8S-9, U1 | [K8S-9-live-tls-two-accounts.png](K8S-9-live-tls-two-accounts.png) | Rendered terminal transcript of curl through the TLS ingress (TLS 1.3, certificate verified against the self-signed cert, HTTP redirected with 308): a second account registers and logs in, a wrong password and a missing token give 401, each account lists only its own ideas (A 5, B 0), and B asking for A's idea gets 404. Done with curl because the browser cannot resolve `idea-validator.local` without a hosts entry. |

| M10, FT-7 | [M10-live-tuned-scorer.png](M10-live-tuned-scorer.png) | Rendered terminal transcript: the scorer pod loads `/models/scorer-lora-v1.gguf`, whose sha256 equals the release asset; `scripts/scorer_check.py` returns 10 of 10 valid scores tagged `scorer-lora@v1` (p50 34 s); one full Validate run records `scorer-lora@v1` on all six scores. |

| GIT-4, SS-2 | [GIT-4-merge-conflict-pr59.png](GIT-4-merge-conflict-pr59.png) | PR #59 after the deliberate conflict: PR #58 merged first and changed the same sentence in `docs/decisions.md`; the commit "Merge origin/main into docs/ghcr-public-b (resolve the deliberate conflict)" resolves it on the branch; 21 checks passed; merged. Both branches were opened by Zain. |
| GIT-4, SS-2 | [GIT-4-conflict-banner-pr63.jpeg](GIT-4-conflict-banner-pr63.jpeg) | Ahmad's PR #63 after Zain merged PR #61 (same sentence in `docs/decisions.md`): "This branch has conflicts that must be resolved". Screenshot taken by Ahmad. He resolved it in his branch; the merged PR #63 holds the resolving commit "Merge origin/main into docs/conflict-ahmad". |
| GIT-4, SS-2 | [GIT-4-merged-pr63.jpeg](GIT-4-merged-pr63.jpeg) | Ahmad's PR #63 merged: his two commits (his wording, then "Merge origin/main into docs/conflict-ahmad (resolve the deliberate conflict)"), Zain's approval, 21 checks passed. Screenshot taken by Ahmad. |
