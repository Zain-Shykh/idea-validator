# A5 retrieval evaluation

## Part A — Specification

Compare keyword, vector, reciprocal rank fusion, and fusion with MiniLM on the pinned A4 snapshot. Reuse the production candidate, filter and ranking logic. Resolve chunks to unique cards before scoring recall@5, recall@10, MRR and nDCG@10. Produce a blinded review sheet of at least 20 queries and run an unjudged real-database pilot.

## Part B — Plan

1. Verify the A4 parent, snapshot, and disposable seed receipt.
2. Expose the production rankings internally and build the evaluator and metric tests.
3. Write query intents independently of candidate results, pool and blind the candidates, and verify the pilot.
4. Hand the sheet to Ahmad and Zain. Official judgments, baseline, ADR results and the CI gate belong to the next pass.
