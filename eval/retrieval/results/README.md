# A5 provisional retrieval comparison

ChatGPT judged the blinded titles and excerpts without seeing retrieval rankings,
per the provenance supplied with the completed sheet. The 365 binary judgments
include 32 positives across 12 queries. Twelve complete pools had zero judged
positives, zero pools were unjudged, and zero were empty. Zero-positive pools
do not establish that the corpus lacks relevant cards. Recall is pool-relative.

| Method | Recall@5 | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| keyword | 0.0500 | 0.0833 | 0.0833 | 0.0717 |
| vector | 0.4544 | 0.5671 | 0.5931 | 0.5300 |
| rrf | 0.5044 | 0.5837 | 0.6209 | 0.5547 |
| rrf_minilm | 0.7036 | 0.9345 | 0.6479 | 0.7114 |

Keyword-only returned zero hits for 23 of 24 queries. Eleven had judged
positives. At rank 10, RRF recovered 17 of 27 positive cards across 8 of those
queries, and RRF+MiniLM recovered 24 of 27 across all 11. When there are no
keyword hits, RRF uses only the vector candidates. Reranking changes their order.

| Query | Keyword hits | Status | Positives | RRF positives @10 | RRF+MiniLM positives @10 |
|---|---:|---|---:|---:|---:|
| q01 | 0 | scored | 2 | 1 | 2 |
| q02 | 0 | scored | 6 | 4 | 6 |
| q03 | 8 | scored | 5 | 3 | 5 |
| q04 | 0 | scored | 7 | 4 | 5 |
| q05 | 0 | zero_relevant | 0 | — | — |
| q06 | 0 | zero_relevant | 0 | — | — |
| q07 | 0 | zero_relevant | 0 | — | — |
| q08 | 0 | zero_relevant | 0 | — | — |
| q09 | 0 | scored | 1 | 1 | 1 |
| q10 | 0 | scored | 1 | 0 | 1 |
| q11 | 0 | scored | 1 | 0 | 1 |
| q12 | 0 | zero_relevant | 0 | — | — |
| q13 | 0 | scored | 1 | 0 | 1 |
| q14 | 0 | zero_relevant | 0 | — | — |
| q15 | 0 | zero_relevant | 0 | — | — |
| q16 | 0 | scored | 3 | 2 | 3 |
| q17 | 0 | zero_relevant | 0 | — | — |
| q18 | 0 | zero_relevant | 0 | — | — |
| q19 | 0 | scored | 2 | 2 | 2 |
| q20 | 0 | scored | 2 | 2 | 1 |
| q21 | 0 | zero_relevant | 0 | — | — |
| q22 | 0 | zero_relevant | 0 | — | — |
| q23 | 0 | scored | 1 | 1 | 1 |
| q24 | 0 | zero_relevant | 0 | — | — |

The [JSON report](chatgpt-provisional.json) contains per-query metrics for
all four methods and status for every query. Label IDs and values are
preserved in [chatgpt-labels.csv](chatgpt-labels.csv). Independent human
review and an accepted baseline are pending under the A5 plan. The gate
mechanics are tested with fixtures and are inactive in CI.
