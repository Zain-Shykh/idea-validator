# Screenshots and Captions (SUB-3)

Save files in this folder as `SS-<n>-<slug>.png`. Each needs a **one-line caption**.

| ID | Required screenshot | Owner | File | Caption | Done |
|----|--------------------|-------|------|---------|------|
| SS-1 | Protected `main` and a PR with required checks | Ahmad | [SS-1-a11-protection.png](SS-1-a11-protection.png) | Rendered transcript: GitHub API reports protected main; the required-check query reports no checks for PR #41. Live: [branches page](SS-1-live-branches.png) (shield on `main`, 20/20 checks) and [PR #52 checks](SS-1-live-pr-checks.png). The branch-rule settings page needs a login and is not captured. | [~] |
| SS-2 | The merge-conflict PR | Both | [SS-2-a11-merge-conflict.png](SS-2-a11-merge-conflict.png) | Rendered transcript of a conflict between two of Ahmad's A11 branches and its merge commit `9ccb601`. A real screen capture and the two-member conflict are pending. | [~] |
| SS-3 | A green and a failing GitHub Actions run | Ahmad | [SS-3-a11-actions.png](SS-3-a11-actions.png) | Rendered transcript of GitHub CLI output for the failing and corrected A10 runs. A real screen capture is pending. Live: [failing run](SS-3-live-actions-failing.png) (PR #49, Python checks failed) and [green run](SS-3-live-actions-green.png) (merge of #51). | [~] |
| SS-4 | A green and a failing Jenkins run | Ahmad | [SS-4-a10-rehearsals.png](SS-4-a10-rehearsals.png) | Disposable Jenkins shows successful and deliberately failed A10 rehearsals. Live: [Jenkins build history](SS-4-live-jenkins-builds.png), build #1 failed in deploy (job parameters missing) and #2 passed (build, scan, push, deploy, TLS smoke). | [x] |
| SS-5 | All pods running | Ahmad | [SS-5](SS-5-all-pods.png) | Rendered terminal output: every deployment Ready on the Calico minikube profile, with ingress, autoscaler and volumes. | [x] |
| SS-6 | A rollout and a rollback | Ahmad | [SS-6](SS-6-rollout-rollback.png) | Rendered terminal output: a rollout to a missing image keeps the old verdict pods serving, then `rollout undo` restores it. Live: [terminal capture](SS-6-live-rollout-rollback.png) of a bad image (ErrImagePull, old pods keep serving), `rollout undo` and a successful rollout. | [x] |
| SS-7 | The NetworkPolicy test | Ahmad | [SS-7](SS-7-networkpolicy.png) | Rendered terminal output: Tools reaches the approved endpoint; the knowledge-base pod resolves the name but is denied outbound HTTPS. Live: [terminal capture](SS-7-live-networkpolicy.png) of `scripts/netpol_test.sh`: tools reaches the endpoint (HTTP 200), kb is denied. | [x] |
| SS-8 | UI: profile | Ahmad | [SS-8-a9-profile.png](SS-8-a9-profile.png) | Chromium shows an editable versioned student profile from a deterministic Gateway response. | [x] |
| SS-9 | UI: Discover results | Ahmad | [SS-9-a9-discover.png](SS-9-a9-discover.png) | Chromium renders ranked Discover, run spend, and the six M11 dimensions from fixture data. | [x] |
| SS-10 | UI: verdict card | Zain | [SS-10](SS-10-verdict-card.png) | The verdict card in the running app: PIVOT with gates, scores, weights and cited evidence. | [x] |
| SS-11 | UI: challenge | Zain | [SS-11](SS-11-challenge.png) | Challenging demand pain removed the claim because its cited evidence did not support it, and the verdict was recomputed. | [x] |
| SS-12 | UI: what-if version 2 | Zain | [proposals](SS-12-whatif-proposals.png), [result](SS-12-whatif-v2.png) | "What would make this GO?" proposals, and the new idea version after applying one (66/100, BORDERLINE). | [x] |
| SS-13 | UI: INSUFFICIENT EVIDENCE card | Zain | [SS-13](SS-13-insufficient-evidence.png) | INSUFFICIENT EVIDENCE: no independent complaint source was found, and the card says what is missing. | [x] |
| SS-14 | A trace | Zain | [SS-14](SS-14-trace.png) | Trace of one Validate run, rendered as a table from M13's trace API (first 60 calls). | [x] |
| SS-15 | The dashboard | Zain | [SS-15](SS-15-dashboard.png) | The Operations dashboard: runs, cost per verdict, cache hits, fallbacks, approvals, blocked injections and latency per agent. | [x] |
| SS-16 | A drift report | Zain | [SS-16](SS-16-drift-report.png) | The drift report, rendered as a table from M13's drift API. | [x] |
| SS-17 | The retrieval result | Ahmad | [SS-17-a11-retrieval.png](SS-17-a11-retrieval.png) | Rendered summary of the frozen-corpus rerun of the provisional four-method A5 result. A real screen capture is pending. Live: [GitHub-rendered result](SS-17-live-retrieval.png). | [~] |
| SS-18 | The fine-tuning comparison | Zain | [SS-18-z9-comparison.png](SS-18-z9-comparison.png) | Rendered table of the base, tuned and hosted comparison on 62 approved test rows. A real screen capture is pending. Live: [GitHub-rendered comparison](SS-18-live-comparison.png). | [~] |
