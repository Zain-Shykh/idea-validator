# A5 retrieval evaluation

## Part A — Specification

Compare keyword, vector, reciprocal rank fusion, and fusion with MiniLM on the pinned A4 snapshot. Reuse the production candidate, filter and ranking logic. Resolve chunks to unique cards before scoring recall@5, recall@10, MRR and nDCG@10. Produce a blinded review sheet of at least 20 queries and run an unjudged real-database pilot.

## Part B — Plan

1. Verify the A4 parent, snapshot, and disposable seed receipt.
2. Expose the production rankings internally and build the evaluator and metric tests.
3. Write query intents independently of candidate results, pool and blind the candidates, and verify the pilot.
4. Hand the sheet to Ahmad and Zain. Official judgments, baseline, ADR results and the CI gate belong to the next pass.

## Part C — Pilot evidence

- Base is open A4 #36 at `2f1bbcc96576254c6f7a078fe6f410c06ee80489`.
  Verified the snapshot checksum and matching database seed receipt,
  index `kb-61`, and 1,648 cards. Reused both cached model revisions.
- Frozen `eval/retrieval/queries.yaml` has 24 independently written intents
  with relevance rules. The blinded sheet has 365 distinct query–card
  rows and no labels. The rank mapping is separate.
- The five-query real pgvector pilot completed without timeout in
  0.876–2.285 seconds per query for all four methods combined. DuckDB
  returned 8 keyword-only cards, 49 vector cards and 53 under each
  hybrid variant. The other four queries returned no English FTS matches
  under the production query parser. This is an observed lexical coverage
  issue and does not establish any variant’s relevance.
- `.venv/bin/python -m pytest -q eval/retrieval` passed 3 with one
  integration test deselected. The real integration test passed with
  `-m integration` on the seeded database, proving combined filter parity
  and matching the A4 API’s fused and reranked order. Ruff and mypy passed.
- [Review steps and exact pilot command](../../eval/retrieval/README.md).
  Human judgments, official baseline, ADR-002 numbers and the quality
  gate remain pending.
