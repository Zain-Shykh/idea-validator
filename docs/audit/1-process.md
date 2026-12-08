# Audit 1: requirements fidelity, process, submission

Submitted state: b521cb5 = main = origin/main = tag submission-2026-12-06. HEAD f3cf9de (feat/z13-post-submission) is later work.
Findings apply to b521cb5 unless stated. README.md and k8s/ are identical at HEAD. Read only; no cluster calls (`kubectl kustomize` is local).

## A. Fidelity of docs/requirements.md against the two PDFs
requirements.md is faithful on U1-U10, workflows, modules, data formats, API, verdict maths, FT, AO, git, CI, Jenkins, screenshots and templates. Differences:

| # | Verdict | Sev | PDF wording | requirements.md | Done in project? |
|---|---|---|---|---|---|
| F-1 | NOT MET (omitted) | Low | Description s6 "Submit through GCR" | SUB section never mentions GCR | UNVERIFIABLE from repo |
| F-2 | DRIFT (omitted) | Low | Guide Fig.3 CronJobs "scouts (hourly or daily)", "ingestion + freshness check" | K8S-3 (:537) drops the cadence and the freshness check | Partly: scouts push into KB; drift-report and analyst-recompute CronJobs exist; scout-yc is weekly (`40 3 * * 1`, k8s/base/scout-cronjobs.yaml:151) |
| F-3 | DRIFT (altered) | Low | Description s5.3 "smallest change that changes the verdict" | VE-14 (:422) adds "(to GO)" | Matches the section title "What would make this GO"; code is outside this scope |
| F-4 | PARTIAL (weakened) | Low | Description s5 "your team defines and defends one [formula]" | No ID; only VE-6 "may change with justification" | Report section c states rules and presets but gives no defence of them; ADR-001 defends determinism only |

Additions not in the PDFs (header line 7 calls everything "MUST = graded" unless marked; harmless, no penalty): M1-2 extra screens; M2-4 engine/weights versions; M2-5 metric and UI badge; CI-1 eslint/tsc; CI-6 kubeconform; EVAL-5 recall@k/MRR; extra verdict fields (marked "We add"); K8S-1 M2/M4 deployments; GEN-7 schema paths. M8-5, GEN-9, M6i-4 are drawn from Guide s12/s4.3/Fig.1.

## B. Process and submission

### Non-MET

**LOC-4 / SUB-1 README: NOT MET, High.** "a README that lets someone else start the system" / "with a short list of commands".
- README Quick start applies `k8s/overlays/dev`. That overlay includes component `a1`: `GATEWAY_DEMO_MODE=true`, `PROFILE_DEMO_MODE=true` (k8s/overlays/dev/a1/kustomization.yaml; confirmed with `kubectl kustomize`).
- It pins A1-era images (gateway/profile 58453da, ui ec2d951, 2026-11-29; AI services fa9a9e2, 2026-11-28), older than the real Profile, Gateway, UI and later fixes. The real stack is in overlays a7-a10, which the README never names.
- The Compose step is `scripts/smoke_a1.sh`, a disposable demo that tears itself down (`trap ... down --volumes`).
- No KB seed step in the Quick start.
- README "Status" says "Later phases supply provider access, real data, auth and the full UI." It also says "until images are on GHCR" and "Report draft".
- Not executed end to end; judged from manifests and text.

**GEN-1 review each other: NOT MET, High.** "Both members commit code, review each other's pull requests".
- Ahmad (ahmad12721) has 0 reviews and 0 PR/issue comments on GitHub.
- 34 of 34 merged PRs by Zain have no human review (only Copilot, or none on #15). Zain reviewed all 13 of Ahmad's.
- docs/contribution.md admits "0 submitted reviews". Both-commit part is met (non-merge: Zain 240, Ahmad 74).

**GIT-1: PARTIAL, High.** "no direct pushes, pull requests only, required status checks, one review from the other member".
- Current config is right: 1 approval, 5 required contexts, no force push (`gh api .../branches/main/protection`).
- `enforce_admins=false`. All of Zain's PRs merged without the required approval. docs/decisions.md P-4: "merged ... using admin override".
- Required checks were only set on 2026-12-06 (ai-usage-log; docs/report/evidence-status.md "no required checks").
- No direct pushes after the baseline commit 1e8f33d.

**SUB-2 report content: PARTIAL, High.** "tuning results with a before and after confusion matrix" (Guide s10.4 too).
- Report section c: one baseline matrix only, "there is no after-tuning matrix". Still true at HEAD.
- Minor, submitted PDF: section h still says "Still to do: the final PDF check and the repository link"; section g still speaks of "A7 ... drafts". Section d card count 1,648 vs section f 9,650 is not reconciled.
- All eight required sections exist; body is 10 pages (report-body.pdf), 18 with screenshots.

**SS-9: NOT MET, High.** "the interface (... Discover results ...)".
- The image (U2-live-discovered-ideas.png, PDF p.13) is the History page filtered to "Discovered": two of three rows "Awaiting verdict", no ranking, no reasons.
- Its caption says "Discover results, ideas ranked with a verdict each". That is false. captions.md itself says "The ranked result screen was not captured".

**SUB-5: PARTIAL, High.** "Contribution table, signed by both members ... must match the git history".
- Signatures are typed names; docs/contribution.md: "Ahmad confirmed ... and Zain entered them". Not Ahmad's own signature.
- Counts are a snapshot at 85a2bc7 (30 PRs, 233 commits); submitted history has 34 PRs and 240. Snapshot is disclosed and Ahmad's numbers (13, 74) are exact.
- "Approximate hours" were supplied by Zain.

**FT-3 (team conduct): PARTIAL, High.** "check at least 60 by hand and fix them".
- ai-usage-log 2026-11-30: 71 rows checked by AI, "No person has read these rows"; 2026-12-01: team approval recorded as stated by Zain.
- Report section e discloses "AI-proposed labels that both members approved ... not independent labelling". (Overlaps the fine-tuning audit; count once.)

**EVAL-1 (team conduct): PARTIAL, Med.** "a human verdict for each ... ideally both members label independently".
- Zain's 40 labels were produced by Claude and "approved them unchanged" (ai-usage-log 2026-11-28). Ahmad's were relayed by Zain.
- Report discloses "one member's labels were AI-drafted".

**GEN-2 AI log: PARTIAL, Med.** "what AI wrote, what you changed and why".
- 39 of 69 rows have 6 cells in a 7-column table, so one of the columns is missing (mostly "Why"; later rows put "Reviewed by Zain" where changes belong).
- 22 lines carry "not yet reviewed" / "to review" / "pending" notes, against "You are responsible for every line".

**GIT-2: PARTIAL, Med.** "One issue per task, linked to its pull request".
- 16 of 47 merged PRs have a linked closing issue (9 Zain, 7 Ahmad).
- Issues #64-#69 for A7-A11/Z12 were created 2026-12-06, after the A7-A10 PRs merged on 11-30, and are not linked. Fix/docs PRs #47-#63, #70-#73 have none.

**SS-1: PARTIAL, Low.** "protected main and a pull request with required checks".
- Shows a shield icon on main and PR #52 "Checks 20" with the list collapsed; no check is shown as "Required" and no protection rule is shown. (The SS-2 banner does show a "Required" tag.)

**GEN-1 explain whole system: UNVERIFIABLE.** Needs the viva.

**SUB (GCR upload): UNVERIFIABLE.** HEAD holds docs/report/i243126_i243006_report.pdf (identical to HEAD report.pdf, with an updated section h not in the tag). Which file went to GCR cannot be known.

### MET
- GEN-3 data collection: HN Firebase/Algolia, GitHub REST, yc-oss static JSON with robots on (config/sources.yaml). Note: yc-oss is a third-party mirror, not an official YC API.
- GEN-4: no key patterns in the tree or history (`git log --all -G`); .env.example present.
- GEN-5, GEN-6 (SS-5), GEN-7 (libs/common/schemas), GEN-8 (common/service.py:207,211; ui/nginx.conf), GEN-9.
- GIT-3: conventional form throughout apart from one `Revert "..."` (also non-standard types data/wip). GIT-4: PRs #61/#63 (docs line), resolving commit 476e74b. GIT-5 layout.
- LOC-1, LOC-2 (compose includes all services), LOC-3.
- SUB-1 repo public and contents present (README clause above). SUB-2 page limit. SUB-4: 6 ADRs with all template fields (ADR-002/005 have stale lines: "No required quality check is enabled", "~1-4 s"). Contribution table follows the template.
- SUB-3 captions are one line each. SS-2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18 show what is required. Notes: SS-4 caption says "deliberately failed runs" but the pictured failure #1 was accidental (report section g: job parameters missing). SS-14/16 are raw JSON, hard to read at PDF size. SS-10-16 are partly from the local app, not the cluster.
