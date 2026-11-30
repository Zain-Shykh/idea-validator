# Submission evidence status

Platform evidence includes hosted CI and local Jenkins rehearsals. Live Calico acceptance has a separate gate.

| Item | Observed or remaining evidence |
|---|---|
| SS-1 | GitHub returned `protected: true` for `main`. `gh pr checks 41 --required` reported no required checks. Detailed classic branch rules returned HTTP 403 with the current token. Required-check evidence is incomplete. |
| SS-2 | Two report edits conflicted on the same line in `evidence-status.md`. Merge commit `9ccb601` includes both parents and the resolved wording, with no unmerged paths. The A11 PR carries that commit. |
| SS-3 | The initial A10 hosted run failed one delivery test. The corrected final SHA passed all checks. |
| SS-4 | Disposable Jenkins runs #5 and #6 succeeded and failed intentionally on A10’s final SHA. The failed run skipped publication and deployment. |
| SS-5–7 | Live pods, rollout/undo, and Calico enforcement require a dedicated authorized context and adequate Docker capacity. |
| SS-8–9 | Profile and Discover screenshots are already in A9. |
| SS-10–16, 18 | Zain owns this evidence. |
| SS-17 | A rerun of the frozen A5 score command exactly matched the checked-in provisional comparison. |
| Contribution sign-off | Both members need to confirm the history, enter roll numbers and hours, and sign. |
| Final report | Ahmad’s report sections and shared drafts are rendered. Sections a, c, e and f and the final integrated PDF remain pending. |
