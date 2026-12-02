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

## Test report

- A4 #36 was open at `2f1bbcc96576254c6f7a078fe6f410c06ee80489`
  and its final hosted checks passed. A5 is independent. The A4 seed
  checksum and database receipt matched index `kb-61`.
- KMeans uses normalized mean chunk vectors, single-threaded CPU math,
  seed 4032 and cosine silhouette on a fixed sample up to 600 cards.
  It evaluates k=20,25,…,60, subject to corpus size. Small corpora use
  one cluster. A lower k wins equal scores. Names are the three strongest
  class TF-IDF terms after removing English stop words and web boilerplate.
  Membership hashes define IDs. Changes in corpus membership, versions
  or configuration can change membership and names.
- Match uses binary term-space cosine on skills and interests, filters
  on supplied wish terms, and weights rising/flat/saturated at 1.2/1/0.8.
  It avoids a second encoder. A4 has no industry hints. See D-031.
- Monthly bins cover the last twelve complete UTC months. No dates are
  inferred from fetch time. GitHub repository and YC company publication
  events count once per product, dated at the earliest such event.
  HN items and GitHub issues count as provenance-level mentions. Unobserved
  months are zero; the dataset is not a comprehensive activity census.
  Less than three nonzero months stays flat. Otherwise the normalized
  OLS slope is rising above +5%/month or saturated at the size upper
  quartile and at most +2%/month. These are corpus signals.
- A4 complaint cards (public GitHub issues) group with the first stable
  complaint above 0.80 cosine. Groups with a product summary at 0.75
  cosine or above are suppressed. A singleton can be a candidate, and
  niches without a product comparator yield no gaps. Returned statements
  are representative issue titles and cited IDs are stable KB c0 chunks.
- Recompute is single-writer and transactional. The API rejects stale
  state, with a 15-minute scheduled refresh and explicit manual command.
  The injected failure test proved the previous published snapshot
  survives. No A4 ingestion or retrieval contract changed.
- The real seeded recompute gave **35 niches, 75 candidate gaps in 8
  niches, 85 distinct resolved citations**. The remaining 27 niches
  had no qualifying complaint group. Primary coverage was 658 HN,
  376 GitHub and 614 YC cards. There were 709 HN, 378 GitHub and
  615 YC source records after cross-source mapping.
- Identical date and seed produced identical complete reports,
  SHA-256 `9a6f9f57be9ad6078f43d041039110b997d58373177d2e8f128bb416f9f98cba`.
  The actual M3 Peers and Discover niches step exercised real Analyst and
  KB ASGI apps on Postgres. It entered IDEATE with grounded evidence
  and returned RESULT for an unmatched wish. M12 used its local scan
  fallback. No paid calls or full M8 generation were run.
- [Captured real seeded smoke](../evidence/a6-seed-smoke.json) has the
  exact resolved citations, match score, and twelve-month bins.
  [Setup](../setup.md#a6-analyst-and-discover) gives local and live Job commands.

The focused pytest run passed 81, with 11 integration tests deselected.
The A6 Postgres rollback test passed separately. Independent review
ran 19 Analyst/A1 route tests and found the dependency-independent
issues addressed above. Live Calico remains pending because the dedicated
profile is absent.

The exact scheduled command ran successfully in a read-only, non-root
Analyst image on the scoped Postgres network:
`docker run --rm --read-only --network idea-validator-a4-resume_default --env-file .venv/a4-runtime/db.env -e POSTGRES_HOST=postgres -e ANALYST_DATABASE=a4_seed_test --entrypoint python idea-validator-analyst:a6-final -m analyst.store --as-of 2026-11-29`.
The image was built from the Analyst Dockerfile using cached wheels for
dependency installation. Its recompute matched the host digest. Ruff,
mypy (142 files), registry, contract export, both Compose renders and
strict manifest validation (61 resources) passed. Source image discovery
is unchanged at 14.

The seeded Discover smoke also selected a matching niche without usable
gap evidence and verified the existing RESULT path. The [draft PR #40](https://github.com/Zain-Shykh/idea-validator/pull/40)
requests Zain's review against the verified A4 branch.

The single full default run, `.venv/bin/python -m pytest -q`, passed
**1,885 tests, with 17 deselected**, in 335.68 seconds. The final focused
run also includes the two additional exact threshold boundary fixtures
written after full-suite collection.
