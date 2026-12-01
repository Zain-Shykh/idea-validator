# A11 submission evidence

A11 is stacked on A10 PR #45 at `56f7247` for the real UI and delivery evidence.
It covers Ahmad’s report sections d and g, the shared architecture and limits
sections b and h, and the submission evidence Ahmad is assigned in the
work-distribution plan. Zain retains sections a, c, e and f and his screenshots.

## Delivered

- A four-page [working PDF](../report/report.pdf) and editable
  [HTML source](../report/report.html). The four Zain sections remain explicitly
  reserved and the assembled report limit is ten pages.
- [Corpus and retrieval evidence](../evidence/screenshots/SS-17-a11-retrieval.png)
  backed by the actual A4 snapshot and the frozen A5 rankings. The provisional
  judgment provenance is retained.
- [Screenshot register](../evidence/screenshots/captions.md) with the protected
  main check, actual merge conflict, Actions runs, Jenkins rehearsals,
  existing A9 UI, and retrieval evidence. The required-check half of SS-1
  and the live SS-5–7 remain open.
- [Contribution snapshot](../contribution.md) with authored PRs, GitHub
  reviews and commit counts from frozen refs. Both signatures, hours and
  roll numbers remain for the members.
- An [evidence status register](../report/evidence-status.md) that includes the
  A11 conflict rehearsal between two of Ahmad's branches. The resolved merge has
  two parents. It did not change a shared branch. The two-member conflict in
  [work distribution](../work-distribution.md) is still open. The SS-1, SS-2,
  SS-3 and SS-17 images are rendered text, so real screen captures are pending.

## Verification

- Ran `PYTHONPATH=services/kb/src .venv/bin/python eval/retrieval/evaluate.py score --rankings eval/retrieval/review/rankings.json --judgments eval/retrieval/results/chatgpt-labels.csv`. The parsed result exactly equaled the committed provisional JSON. Twelve of 24 pools were eligible for macro scoring.
- Printed the working report with headless Chromium. Parsed the PDF with
  pypdf and verified four pages, each carrying the intended section heading.
- Inspected PRs #41, #42, #43 and #45 for reviews, conversation comments and
  inline comments. There was no actionable feedback on those drafts at this
  snapshot. Zain’s pending A7 review request was preserved.
- GitHub reported that `main` is protected. The current token could not read
  the full classic protection settings and the CLI did not report required
  checks for PR #41. No protection settings changed.

## Closeout audit

The [evidence register](../report/evidence-status.md#closeout-snapshot) records
the exact verified heads, review states, available Zain evidence, integration
conflicts and missing inputs by owner. The regenerated PDF links the available
Z9 and Z11 material with its scope limits.

## Remaining gates

The executor has no authorized Calico context and still has two CPUs and less
than 1 GiB free. The prior Minikube attempt exhausted Docker storage. No new
attempt or live check was run. A7/A8 storage and ingress checks remain ahead
of the A10 release, policy, HPA and resource measurements.

Z10 PR #23 remains separate. The A10-based stack lacks the Job manifest,
evaluation Dockerfile, resolved labels and an approved real baseline. The
current Z10 evaluator needs A7-issued accounts and saved profiles. These
inputs block a live nightly comparison and the corresponding report evidence.
A5 independent human judgments are also pending. The working PDF and
evidence do not supply human decisions or signatures.
