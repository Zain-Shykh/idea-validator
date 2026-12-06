# A5 retrieval pilot and review

The frozen A4 corpus is index `kb-61`, from
`data/snapshots/cards-20261129.jsonl.gz`. Its SHA-256 is
`3fdc92808fee625719a1601a8706fc5a32703bfe7840b867ceb30ab87bac041d`.
The collector checks the file and the seed receipt before evaluating.
It makes only read queries to the seeded database.

## Human review

1. Ahmad and Zain each copy [judgments.csv](review/judgments.csv) to a
   separately named file. Keep the query and card IDs and headers. Avoid
   opening [rankings.json](review/rankings.json) until judging is finished.
2. Fill only the `relevant` field. Use `1` when the card meets the row's
   query-specific rule and `0` when it does not. Read the title, excerpt,
   and public source if needed. Leave uncertain rows blank for discussion.
3. Return both CSVs. Compare disagreements and save a separate adjudicated
   CSV. Keep original sheets for review provenance. Score the adjudicated
   file against the committed mapping:

```bash
PYTHONPATH=services/kb/src .venv/bin/python eval/retrieval/evaluate.py score \
  --rankings eval/retrieval/review/rankings.json --judgments /path/to/adjudicated.csv
```

The 24 query intents in [queries.yaml](queries.yaml) include exact product
names, lexical terms, paraphrases, problem descriptions and a deliberately
sparse domain. Filters cover source, date, niche, and combinations.
The sheet pools the first ten unique cards from each method, removes
duplicates, and orders by opaque card ID inside each query. The visible
excerpt comes from the stored card, independent of ranking.

For a query with complete positive and negative pooled judgments, Recall@5
and Recall@10 divide the positive cards in the first 5 or 10 unique ranks
by the number of positive cards in the pool. MRR uses the reciprocal of the
first relevant unique rank over the returned candidate list, or zero when
no positive is returned. nDCG@10 uses binary relevance and log discount
against an ideal ordering of the known positives. Macro means give equal
weight to eligible queries. Incomplete pools, empty pools, and completely
judged pools with zero positives are reported separately and excluded
from macro means. This is pooled evaluation. Relevance outside the pool
is unknown.

## Reproduce the pilot

For the retained disposable seed in this Codespace:

```bash
docker compose --env-file .venv/a4-runtime/db.env -p idea-validator-a4-resume up -d --wait postgres
source .venv/a4-runtime/client.env
export KB_DATABASE_URL="${KB_TEST_DATABASE_URL%/*}/a4_seed_test"
export KB_MODEL_DIR="$PWD/.venv/a4-models" PYTHONPATH=services/kb/src HF_HUB_OFFLINE=1
.venv/bin/python eval/retrieval/evaluate.py pool --only q01 q03 q04 q16 q20 --output .venv/a5-pilot-rerun
```

Omit `--only` for all 24 queries. Always use a fresh output directory.
If the disposable seed is absent, restore the verified snapshot in a fresh
disposable DB with `.venv/bin/python -m kb.snapshot seed
data/snapshots/cards-20261129.jsonl.gz`. Use the cached A4 model revisions.

The methods use production English FTS and BGE cosine top 50, RRF
constant 60, and MiniLM on the first 30 fused chunks. Scoring resolves
chunks to unique card IDs in first-occurrence order. The service-facing
similarity field remains clipped cosine. The separate [pilot](pilot.json)
records the top ten evidence IDs per method, total distinct returned cards,
and shared four-way elapsed time (one candidate pass plus reranking).
The full ranking mapping includes all candidates and the query filters.

The judgment sheet is deliberately blank. Pilot timings and IDs are
observations. No quality scores are assigned to the unjudged queries.
The official baseline, ADR-002 numbers and CI quality threshold wait
for the adjudicated labels.

## Provisional scored comparison

The [scored report](results/README.md) preserves ChatGPT's blinded
judgments separately from future human judgments. Reproduce it with
the score command above and `--judgments eval/retrieval/results/chatgpt-labels.csv`.

## CI gate (CI-4, EVAL-5)

The `Retrieval quality gate` job in `pr-checks.yml` seeds the frozen snapshot into a
disposable pgvector database, runs the 24 queries, scores them against
[chatgpt-labels.csv](results/chatgpt-labels.csv) with `score --lenient`, and compares the result
with [baseline.json](baseline.json) using `gate.py`. Exit status 1 means hybrid+MiniLM Recall@5
or MRR fell by more than 0.02; invalid or empty reports exit 2. `--lenient` ignores labels for
cards that are no longer pooled and counts newly pooled, unlabelled cards as not relevant, so a
retrieval change can be scored without a new judging round.

**The baseline is ChatGPT's blinded judgments, reviewed by Zain.** It was not judged independently
by two people. If Ahmad and Zain judge and adjudicate the sheet, score that file with
`score --lenient`, replace `baseline.json` and `chatgpt-labels.csv` in the same PR, and update
this paragraph. Run the job's commands locally with `KB_DATABASE_URL`, `KB_MODEL_DIR` and
`PYTHONPATH=services/kb/src` set as in the workflow.
