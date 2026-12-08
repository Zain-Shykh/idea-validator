# Z13 — Better complaint search (fewer wrong "insufficient evidence")

| Field | Value |
|-------|-------|
| Phase | `Z13` from `docs/implementation-plan-zain.md` |
| Owner | Zain (changes in Ahmad's M4, M5 config, M6, M7 approved by Zain for this phase; Ahmad to review) |
| Author | Claude Code |
| Branch | `feat/z13-complaint-sources` (on top of `eval/baseline-rerun`, PR #49) |
| Status | Implementing |
| Requirement IDs | VE-4a, M4-1, M4-3, M5-1, GEN-3, ETH-1..4 |

## Part A — Specification

### A1. Objective
In the Z10 baseline 37 of 40 ideas ended `INSUFFICIENT_EVIDENCE`. Find real complaints that exist but are missed. The evidence gate (3 sources, 2 platforms) does **not** change.

### A2. Context: two causes
1. The deep search asks with pairs of title words ("keeps diagrams"). People with the problem do not write that.
2. Complaints come from two developer platforms only (Hacker News, GitHub).

Prototype on 8 labelled ideas (live APIs, model-written searches, existing `relevance@v1` filter): 3 of 8 had ≥ 3 relevant results on ≥ 2 platforms. It judged all search results directly, so it is an upper estimate of the full system.

### A3. Scope
**In:** model-written search words and Stack Exchange site choice (M9, used by M3); Stack Exchange connector (M4, M5 policy, M6, M7); rerun of the 40 ideas.
**Out:** gate or threshold changes; Reddit (needs Reddit approval); app store reviews (terms not confirmed).

### A4. Acceptance criteria
| # | Req | Criterion | Verified by |
|---|-----|-----------|-------------|
| 1 | VE-4a | When demand is short, the deep search uses the planned queries and sites; if planning fails, the title pairs are used and the run continues | orchestrator tests |
| 2 | GEN-3, M5-1 | Stack Exchange is read only through its official API on the allow-list, within a rate limit; each card keeps the question URL | connector, policy tests |
| 3 | M4-1 | A Stack Exchange question becomes a card tagged `complaint` with source `stackexchange` | scouts, kb tests |
| 4 | AVOID-4 | The planner only returns search words and site names; unknown sites are dropped | validators, scouts tests |
| 5 | — | 40-idea rerun reported next to the baseline, including false GO | `eval/results/` |

### A5. Interfaces (all additive)
- `POST /search-plan` on validators: `SearchPlanRequest{run_id, idea}` → `SearchPlan{queries, sites}`.
- `ScoutRequest.sites: list[str] = []`.
- Source name `stackexchange`; prompt `search_plan@v1`; `ORCH_SCOUT_SOURCES` default adds `stackexchange`.

### A6. Source terms (checked 2026-12-05)
- Stack Exchange API: official, no key needed, 300 requests per day per IP without a key (a free key gives 10,000; not used). Obey `backoff`. Attribution required: cards link to the question. Content is CC BY-SA.
- https://api.stackexchange.com/docs/throttle , https://stackoverflow.com/legal/api-terms-of-use
- No author names or profiles are stored (ETH-3).

### A7. Failure handling
| Case | Behaviour |
|------|-----------|
| Planner unavailable or empty | title pairs, no Stack Exchange sites chosen: default sites |
| Daily quota used up | source fails, other sources continue |

### A10. Risks
| Risk | Mitigation |
|------|-----------|
| Feature requests on GitHub are weak complaints | relevance filter; report which platforms carried each verdict |
| More verdicts, more false GO | rerun reports false GO next to agreement |

## Part B — Plan
| # | Task |
|---|------|
| 1 | Connector, source policy, KB and analyst accept `stackexchange` |
| 2 | Contracts, `/search-plan`, orchestrator uses it |
| 3 | Tests, gates |
| 4 | Rerun 40 ideas, report, docs, PR |

## Part C — Implementation and test report

### 40-idea rerun (2026-12-07/08, build 7c02548, `gemini-flash-lite-latest`)

Results: `eval/results/eval-z13-7c02548.json`, log `docs/evidence/eval/z13-rerun-9009.log`.

| | Before (417d2cb) | After |
|---|---|---|
| INSUFFICIENT_EVIDENCE | 34 | 27 |
| NO-GO / PIVOT / GO | 3 / 1 / 0 | 5 / 1 / 0 |
| FAILED runs | 2 | 7 |
| Agreement / kappa | 0.15 / 0.068 | 0.125 / 0.055 |
| False GO on human NO-GO | 0 | 0 |

Not a controlled comparison: the model changed (`gemini-3.1-flash-lite` before), and 54 of 310 model
calls failed (provider 503). All 7 failed runs ended with `KB_UNAVAILABLE` after `search_kb`
timeouts. The regression gate failed (errors 7, evidence_cited_ratio 0.85). Criterion 5 is reported;
no improvement in agreement is shown.

Follow-up (2026-12-08): cause of the `search_kb` timeouts. The KB reranker is CPU-bound: with
rerank, one search takes 1.3 s and 8 concurrent searches take about 9.5 s each (0.4 s without
rerank), against a 10 s validator timeout. `VALIDATORS_KB_TIMEOUT_S` default raised to 30 s.
Not yet verified by a rerun.
