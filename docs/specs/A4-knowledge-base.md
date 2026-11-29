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
