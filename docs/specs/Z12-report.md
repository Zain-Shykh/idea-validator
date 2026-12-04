# Z12 — Report and submission

| Field | Value |
|-------|-------|
| Phase | `Z12` |
| Owner | Zain (own sections), shared with Ahmad |
| Author | Claude Code session |
| Branch | `docs/z12-report` |
| Status | In review (blocked items in C) |
| Requirement IDs | SUB-1..5, GEN-2 |
| Depends on | Z9, Z10, Z11 results; screenshots; signatures |

## Part A — Specification
Deliver Zain's report sections (a, c, e, f, shared h) in `docs/report/report.html`, render the PDF
(at most 10 pages), refresh the contribution snapshot. Every number comes from a committed file or a
recorded run; anything not measured is marked pending. Out of scope: Ahmad's sections, screenshots,
signatures, hours, roll numbers.

| # | Req | Acceptance criterion | Verified by |
|---|-----|----------------------|-------------|
| 1 | SUB-2 | Sections a–h present, PDF at most 10 pages | `pdfinfo` |
| 2 | SUB-2c, e, f | Numbers match the committed results | review against `eval/results`, `config` |
| 3 | SUB-5 | Counts match `git log` and `gh pr list` | commands above |

## Part B — Plan
Edit `report.html`, print with headless Chrome, refresh `contribution.md`, update records. No code,
so no testing subagent.

## Part C — Report
Done: sections a, c, e, f and Zain's part of h; PDF 8 pages; contribution counts refreshed.

**Left open (blockers)**

| # | Item | Waits for |
|---|------|-----------|
| 1 | An after-tuning confusion matrix (tuning kept the current rules) | better evidence coverage |
| 2 | Dashboard and cluster eval Job in section f | Z10-R3, R4 |
| 3 | Screenshots SS-10..16; a real capture for SS-18 (a rendered table is in place) | a cluster with the whole stack and the UI; owner |
| 4 | ADRs with final measured numbers | Z10, Z11 measurements |
| 5 | Ahmad's signature; both to correct the estimated hours | members |
| 6 | README start-up test on a clean checkout | Ahmad |
| 7 | ~~Owner reads the AI-drafted sections~~ stated reviewed by Zain 2026-12-04 | — |
