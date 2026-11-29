# A3 — Scouts

| Field | Value |
|---|---|
| Owner | Ahmad |
| Branch | `feat/a3-scouts` |
| Status | In progress |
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
