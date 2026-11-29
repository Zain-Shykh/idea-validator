# A3 — Scouts

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a3-scouts` |
| Status | Draft PR #33. Live Calico Job acceptance pending. |
| Base | Open A2 #32 at `796737d791136b9c6b16f92a2fc94998ddbbcebd` |
| Requirements | M4-1–4, ETH-1–4, K8S-3, U4 |
| Architecture | §§7.2, 9.1, 10.2, 17 |

## Part A — Specification

### Objective and context

Collect bounded public Hacker News, GitHub and YC records through A2 Tools. The on-demand response stays Z0-compatible. Scheduled Jobs run the same collector every six hours, daily and weekly respectively.

### Acceptance criteria

| Requirement | Proof |
|---|---|
| M4-1, ETH-1/3/4 | Connector tests verify approved requests, native identity, deduplication, optional upstream timestamps, valid public URLs and A2 provenance. |
| M4-3, ETH-2 | Collection tests verify bounded pages, partial source failure, 402 stop, bounded Retry-After, 451 denial, and five-failure circuit protection. |
| M4-4, U4 | Real M3 client → Scout → actual Tools → mocked source. Validate the exported Scout response schema. |
| M4-2, K8S-3 | Three CronJobs reuse the bounded CLI and existing image. Check strict render, built image CLI and pending Calico Job execution. |
| A4 boundary | Demonstrate typed POST /ingest with an in-process receiver and current 501. With the receiver disabled or unavailable, no card IDs are reported. |

### Interfaces and scope

Emit shared `RawItem` records containing source ID, public URL, fetch time and provenance. `ScoutResponse.fetched` counts successful Tools page replies. Report collected records separately from acknowledged card IDs. Keep the receiver off by default until A4 implements KB `POST /ingest`. Explicit CLI output can export local JSONL, while the default scheduled logs contain only summary metadata. A4 owns durable staging, ingestion, cross-source dedupe and the 1,500-card target. Optional Product Hunt and Reddit remain deferred.

### Assumptions and failure handling

Respect the A2 20-page fallback and the M3 120-second timeout. Continue other sources after recoverable errors. Close a source after five consecutive technical failures within a process. Report deferral without indefinite sleep. Preserve one run ID and never retry an ambiguous ingest write.

## Part B — Plan

1. Define bounded connector plans and shared RawItem normalization.
2. Implement the Tools transport, collection budget and failure handling, and optional typed KB receiver.
3. Use the same collector in the API and CLI. Register three CronJobs and verify their internal policy paths.
4. Run the separate review, local gates, live source samples and the deployed-image CLI. Record actual evidence and open the PR.

## Part C — Test report

| Check | Evidence |
|---|---|
| Separate reviewer | 57 passed in the initial focused Scout, Tools and gateway suite. One real CLI invocation per source hit one fixture POST /fetch with 1 normalized record apiece. Review prompted the updated image pin, HTTPS same-host final-location validation and rejection of unsanitized Tools responses. |
| Default suite | `.venv/bin/python -m pytest -q` passed 1,868 tests with six deselected in 259.92 seconds, up 15 passing tests from A2. |
| Focused rerun | `.venv/bin/python -m pytest -q services/scouts/tests services/tools/tests services/gateway/tests eval/behaviour/test_packaging.py` passed 116 tests. |
| Route and failure behavior | `test_real_caller_scouts_tools_chain_and_402_global_stop` exercises M3 Peers → Scout ASGI → Tools ASGI → source fixture. The exported schema validates, one page succeeds, and after Tools returns 402 the third source is untouched. `test_partial_source_failure_keeps_other_source` covers 451, 502 and 504. `test_retry_after_is_bounded_and_deferred` and `test_fifth_consecutive_failure_opens_circuit` cover retries and stop behavior. |
| A4 receiver | `test_exact_a4_contract_and_real_501_do_not_claim_ingestion` verifies the typed wire request and idempotency header, the real KB stub's 501 with no card IDs, and IDs from an acknowledging in-process fixture. No real record was ingested. |
| Packaging | All three `test_scheduled_scouts_share_image_without_joining_service` cases passed. Ran the built non-root Scout image with the exact Cron args on an isolated internal Docker network and a local Tools HTTP fixture. HN exited 0 after 1 call and 1 record, GitHub exited 0 after 2 calls and 2 records, and YC exited 0 after 4 calls and 1 record plus 3 fixture duplicates. Receiver disabled. Only the temporary network and containers were removed. Local build used the pinned Dockerfile stages with offline pip wheels; hosted CI builds the original Dockerfile. |
| Static gates | Ruff lint and format, mypy (131 files), registry (17 entries), contract export, quiet Compose config, and strict Kustomize schema checks passed. 59 valid resources, zero invalid/errors/skipped, and 14 discovered source images. |
| Cluster | Pending. `minikube -p idea-validator status` exited 85 because the profile is absent. Use the context-checked [Job procedure](../setup.md#a3-calico-job-acceptance). A0 admin settings, A1 S2, and A2 Calico/Gemini remain at their earlier evidence levels. |

### Bounded live samples

`PYTHONPATH=services/scouts/src:services/tools/src .venv/bin/python scripts/smoke_a3.py --live hackernews github yc`
used one actual Tools fetch per source. All preserved native IDs, public URLs,
Tools fetch time, requested URL, final `Content-Location` and injection flags.
No logins, new credentials, LLMs, or ingestion. GitHub live exercised
repository search; the issue route uses deterministic fixtures.

| Source | Tools HTTP | Valid unique records per sample | Published / updated timestamps |
|---|---:|---:|---:|
| HN Show HN | 200 | 30 | 30 / 30 |
| GitHub repositories | 200 | 25 | 25 / 25 |
| YC default first batch | 200 | 238 | 238 / 0 |

### A4 collection plan

Stage exports with the existing `RawItem` contract and a unique
`(source, external_id)` key. Implement a durable `POST /ingest` response,
cross-source card deduplication and metric counts for raw, accepted,
duplicate and final unique records. Start with four distinct YC batches
(4 × 238 projected), 24 HN pages over bounded jobs with distinct date or
topic slices (24 × 30 projected), and 12 public GitHub repository/issue
pages over distinct query slices (12 × 25 projected). Cap a run at six
HN/GitHub requests or four YC requests and follow the Tools quotas and
deferral. Do not use fresh run IDs to retry a budget-denied run. Update
the static YC batch selection as needed. The projection is 1,972 raw
candidates at the observed rates. At least 76.1% must survive to reach
1,500 unique cards. Live beyond the first page, the other YC batch sizes,
issue yield, overlap, retention and resulting card counts are unverified.
Measure each slice after A4 ships and adjust the sample plan based on
actual accepted unique cards.

### Review and stack

Review requested from Zain on [draft PR #33](https://github.com/Zain-Shykh/idea-validator/pull/33)
against the open A2 branch. Zain's current M3 defaults to HN and GitHub.
Set `SCOUT_SOURCES=hackernews,github,yc` in M3 when YC is desired. No
shared contract or Zain-owned runtime code changed. A2 does not relay
all upstream Retry-After headers and M3 does not read the Scout diagnostic
headers. These are explicit integration limitations.

The final PR comparison is A3-only against the A2 head. A dry Git merge
against the current Z11 stack reports conflicts in `docs/ai-usage-log.md`,
`docs/architecture/deviations.md`, `docs/checklist.md`, `docs/decisions.md`,
`docs/setup.md`, `docs/implementation-plan-zain.md`, and
`pyproject.toml`. The last two are inherited from the parent stack.
Preserve both tracks' evidence when reconciling. `.env.example` and
`k8s/base/kustomization.yaml` auto-merge in this comparison.

### Review follow-up for PR #33

The example dotenv now sets the Scout service URL and disables publication.
Optional source and Tools config path overrides are commented out. The
A1 UI and demo-mode fixes from main are present. D-029 has an owner
column, and the checklist counts collection as partial until it is ingested.

A bounded live check used the current M3 Peers client and its title plus
first 200 characters request shape, with two pages per source and idea,
through the real Scout and Tools routes. All four Scout requests
returned 200 with two successful Tools replies and zero card IDs.

| Synthetic idea title | HN records | GitHub records |
|---|---:|---:|
| PostgreSQL backup verification | 1 (partial) | 50 |
| Campus laundry queue alerts | 0 | 0 |

The sample confirms sparse and empty results are possible. Publication
remains disabled in Compose, the Scout Deployment and the CronJobs
until A4 delivers durable KB ingestion. Query quality across a larger
sample, live Calico and end-to-end deep-search evidence remain pending.

A4 must preserve the 0–1 similarity convention for `SearchResult.score`,
tag complaint cards with `complaint` in `niche_tags`, implement
`GET /cards/{id}`, and return every known requested evidence ID for
lookups of up to 1,000 IDs with passages of at most 20,000 characters.
These are handoff requirements from Zain's review, with the current M9
and M12 callers as integration evidence. The scorer-model image and
AgentOps-specific policy remain separate ownership follow-ups.

The focused review rerun passed 122 Scout, Tools, gateway and packaging
tests, including loading Scout and Tools settings from the example dotenv.
