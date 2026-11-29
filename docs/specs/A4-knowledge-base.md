# A4 Knowledge Base and ingestion

## Part A — Specification

A4 turns A3 RawItems into durable evidence with the existing Z0 KB contracts. A5 owns relevance judgments and evaluation gates.

| Criteria | Acceptance evidence |
|---|---|
| M6i-1/2/4, DATA-1 | Disposable pgvector migrations, canonical identity, transactional indexing, same-key replay and conflict, fresh chunks after update, and run counts |
| M6-1/2/3/4/7, DATA-3 | Real database vector/keyword fusion and reranking, combined filters, stable citations and current M3 client round trip |
| M6-5 | Source coverage, age and freshness for known dates, last ingestion and monotonic corpus version |
| M6i-3, ETH-6 | Measured three-source corpus, reproducible checksummed snapshot and duplicate-free seed rerun |
| K8S-3 | Strict rendering and scoped seed and scheduled ingest verification |

## Part B — Plan

1. Implement isolated KB migration, transactional raw and card storage, and durable request replay.
2. Implement CPU embeddings, hybrid SQL retrieval, reranking, filters, and typed read routes.
3. Wire Scout publication and build resumable snapshot and seed commands.
4. Exercise disposable Postgres and independent tests, measure real source yield, and report remaining cluster acceptance.

## Part C — Implementation and proof

A4 resumed the original spec and plan and merged the reviewed A3 parent
`dfd327798f6dee94d25a8827ca8900957d92fedd` without rewriting the published
A4 branch. A2 and A3 were open and their reviewed runs passed. The nine
recovered files and original 18 checkpoints were preserved before syncing.
No new source collection or paid model calls were needed.

### Storage and service contracts

- `POST /ingest` accepts a JSON array of Z0 RawItem records, up to 1,500 per
  request. `added` counts new cards, `duplicates` counts inputs mapped to an
  existing card (including content revisions), and `dropped` counts rejected
  inputs. IDs are distinct within a reply and include accepted existing
  cards. The same key and body replay the original receipt across restarts.
  The same key with a different body returns 409. Raw identity, card writes,
  chunks, the version and the receipt commit together.
- Canonical URL, same name/domain, and cosine match at ≥0.95 can map distinct
  source records to one card. Native ID mappings and original source
  provenance remain attached. Primary record revisions keep the card ID and
  refresh chunks. Unknown publication dates remain null. GitHub public
  issue records carry the `complaint` tag. A6 can supply niche tags without
  changing the existing IdeaCard schema.
- `POST /search` applies source, publication date and niche constraints
  inside both candidate selections. It uses pgvector cosine top 50 and
  English FTS top 50, RRF with constant 60, and optional MiniLM reranking
  of the first 30. The public score is clipped cosine similarity (0–1)
  for current M9 thresholds. Rerank sees up to 256 characters per query
  and candidate. The full excerpts remain available in results and
  citation lookup. Passage embedding uses the first 480 characters.
- `POST /evidence` resolves known requested IDs in input order and lists
  unknown IDs. It accepts up to 1,000 IDs. Stored passages are within
  M12's 20,000-character limit. `GET /cards/{id}` returns the Z0 IdeaCard.
  `GET /stats` returns primary source coverage, niche counts, median age,
  known-date 90-day freshness, last source ingestion and index version.
  Niche coverage holes can be derived from counts. Redis retrieval
  caching is pending (D-030). All caller contracts are unchanged.

### Corpus and seed

| Source | Staged records | Distinct staged IDs | Processed inputs | Dropped | Duplicate inputs | Stored RawItems | Searchable cards | Chunks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HN | 720 | 717 | 720 | 8 | 54 | 709 | 658 | 800 |
| GitHub | 393 | 378 | 393 | 0 | 17 | 378 | 376 | 668 |
| YC | 1,721 | 1,721 | 623 | 8 | 1 | 615 | 614 | 828 |
| Total | 2,834 | 2,816 | 1,736 | 16 | 72 | 1,702 | **1,648** | **2,296** |

A 32-input real ONNX pilot committed 32 cards in 23.98 seconds of indexing.
The release used 32-record commits and 16-passage model batches. It
stopped after reaching the three-source target. The remaining YC
checkpoints stayed local. The privacy audit dropped contact-bearing
records and found no credential-shaped values in the exported data.

Snapshot `data/snapshots/cards-20261129.jsonl.gz`, format
`idea-validator-kb-v1`, index `kb-61`, SHA-256
`3fdc92808fee625719a1601a8706fc5a32703bfe7840b867ceb30ab87bac041d`.
Clean seed restored 1,648 cards, 1,702 RawItems and 2,296 chunks in a
different disposable DB. Repeat seed added zero. Every card had its
nonzero c0 vector, and the full sorted citation ID set in both databases
hashed to `617e436aa9e48cbc79ff815cee99eb68305a397b1c9a95278d755418523094fc`.

### Tests and caller handoff

- `.venv/bin/python -m pytest -q -m integration services/kb/tests/integration`
  verifies migrations, retained other schemas, restart replay and payload
  conflict, concurrent duplicate delivery, injected SQL rollback,
  index retries, filtering, the 1,000-ID limit, and real caller wiring.
  M3 → Scout → Tools → controlled source → KB → Postgres returned an
  acknowledged ID, replay kept one card, and search resolved its evidence.
  Independent test pass exercised M9/M12, seed replay and clipped score,
  and caught timestamp narrowing at UTC midnight.
- `PYTHONPATH=services/orchestrator/src .venv/bin/python scripts/smoke_a4.py --url http://127.0.0.1:58066`
  used the current M3 client over HTTP to the seeded Uvicorn KB and real
  pinned FastEmbed models. Real reranking first exceeded M3's budget
  under load. After bounding MiniLM input, searches and citation/card
  lookups returned 200 on all three sources.

| A5 smoke query | Source filter | First resolved evidence ID | Time |
|---|---|---|---:|
| database backup testing | github | `card_0498c8a8#c0` | 2.72 s |
| developer tooling database | hackernews | `card_091e8dd7#c0` | 1.43 s |
| database cloud analytics | yc | `card_d09f820d#c0` | 1.47 s |

These are integration fixture identifiers, not relevance judgments.
A5 should pin the snapshot checksum and search settings above, record
human judgments by stable card ID in `eval/retrieval/queries.yaml`, and
compare keyword-only, vector-only, RRF, and RRF+MiniLM under the same
filters. `services/kb/tests/integration/test_a4_handoff.py` provides a
small deterministic DB fixture for citation and caller checks.

The A1 Compose smoke ran successfully with the current KB fixture and
Scouts code, returning a schema-valid completed verdict with six
dimensions. The fixture keeps Scout publication off. The dev/Compose
A4 mode publishes to `http://kb:8000` and K8s retains independent A2
egress policy. A4 uses the three existing Scout CronJobs for scheduled
ingestion and a separate opt-in seed Job.

The dataset and local runtime portions of S3 are verified. Zain's
FakeKB swap in the Z9 environment is pending. The project Calico
profile is absent. Live seed/Scout Jobs and earlier A0/A1/A2 cluster
evidence remain pending. Exact commands and prerequisites are in
[setup](../setup.md#a4-knowledge-base-and-z9-evidence).

The targeted repository rerun passed 90 tests (10 integration tests
deselected), and the real pgvector suite passed all 10. Ruff, mypy,
registry, schema export, quiet Compose and strict Kustomize validation
passed. The dev and opt-in seed overlays have 60 valid resources, and CI
still discovers 14 source Dockerfiles. The first default-suite run caught
a legacy test that looked for the KB image pin only in the A1 component.
Its assertion now includes the component shared with the seed overlay.

A dry merge with Z9–Z11 identifies inherited documentation, README and
pytest configuration conflicts. Z10 and Z11 also overlap setup. This
check found no conflicting KB migration or snapshot paths. Keep both
tracks' test configuration and evidence when the stacked changes land.

Final default rerun `.venv/bin/python -m pytest -q` passed **1,878**
with **16 deselected** in 411.53 seconds. A4 adds ten passing tests
relative to the originally reported A3 default baseline. The packaged
seed also succeeded from a separate disposable pgvector project and
repeated with zero growth. The local image built with scoped cached
wheels and model files after the normal BuildKit network hit PyPI
timeouts. It verified the checksum and both models on a read-only,
non-root, no-network run. GitHub Actions runs the normal Dockerfile
matrix.

[Draft PR #36](https://github.com/Zain-Shykh/idea-validator/pull/36)
targets the open reviewed A3 branch. Review requested from Zain. The
development overlay pins KB and its seed Job to `a1eb49b`, and the
Scout Deployment and CronJobs to `c2ce34c`.
