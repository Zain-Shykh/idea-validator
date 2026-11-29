# A6 Niche & Trend Analyst

## Specification

Use the shared Postgres KB database and existing chunk embeddings to derive named niches, monthly series, profile matches and citation-backed gaps. Preserve Z0 response shapes and the explicit A1 fixture.

| Requirement | Acceptance |
|---|---|
| M7-1 | Deterministic KMeans and evidence-derived names; identical seeded input produces identical output |
| M7-2/3 | Twelve complete UTC months, upstream dates, separate launches/mentions and tested thresholds |
| M7-4 | Complaint groups scored against products; each citation resolves through KB and existing Discover can consume it |
| Delivery | Atomic rebuild with failure isolation, packaged command, strict manifest validation and separately recorded cluster status |

## Plan

1. Read A4 cards, normalized provenance and mean chunk vectors in one consistent database snapshot.
2. Derive clusters, names, trends, matches and grounded gaps on CPU. Publish a single transactional result.
3. Connect routes and recurring recompute. Verify repeatability, real corpus evidence, caller and fixture paths.
