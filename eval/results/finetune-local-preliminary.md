# Base vs fine-tuned scorer (preliminary)

> Superseded by the three-model [`finetune-comparison.md`](finetune-comparison.md).

**Not the FT-8 comparison:** the hosted model (`gemini/gemini-flash-latest`) answered with
`ServiceUnavailableError`. **The 62 test labels are AI-checked, not hand-checked** (Z9-23). This
summary was written by Claude Sonnet 5.5; no person has reviewed it. Data and method:
[`finetune-local-preliminary.json`](finetune-local-preliminary.json) (its `human_score` fields hold
the AI-checked scores).

| Metric | Base | Fine-tuned | Constant guess (no model) |
|---|---|---|---|
| MAE vs checked labels | 1.30 | 0.85 | **0.79** |
| MAE on the 60 rows both models scored | 1.30 | 0.87 | n/a |
| Within 1 point | 67% | 81% | **87%** |
| Valid-JSON rate | 97% (60/62) | 100% (62/62) | n/a |
| Real-evidence-id rate | 100% | 100% | n/a |
| Latency p50 on this CPU (s) | 44.4 | 39.8 | n/a |
| Tokens out per score | 133 | 97 | n/a |

Model-only MAE and within-1 use valid replies (60 for base, 62 for fine-tuned). The constant guess
uses all 62 rows. Row by row (a reply that is not valid counts as worst): fine-tuned closer on 22,
tie on 31, base closer on 9.

## What it shows

- Fine-tuning improved on the base model: lower error, every reply valid, shorter replies.
- **It did not beat a constant guess** of each dimension's median training score. This run does not
  show that the tuned model judges evidence better than that.

| MAE by dimension | Rows | Base | Fine-tuned | Constant |
|---|---|---|---|---|
| competition | 12 | 2.58 | 0.42 | 0.33 |
| differentiation | 11 | 1.27 | 1.27 | 0.55 |
| feasibility | 14 | 1.43 | 1.07 | 1.29 |
| learning | 14 | 0.58 (12 valid) | 0.57 | 0.43 |
| risk | 11 | 0.55 | 1.00 | 1.36 |

The test set has no `demand_pain` row. Each dimension has few rows.

## Where fine-tuning did not help: risk

Row `5305d52557702e0b` (checked score 2): base answered 2, fine-tuned answered 5 and said the
evidence showed no legal, privacy, safety or platform concern. The base reply's score matched, but
its reason does not support a low score either.

- The fine-tuned model never answered 0 or 1; 10 of the 62 checked scores are 1.
- Likely cause, **not tested**: 24 of the 52 risk training labels are 5, and the training labels are
  unchecked teacher drafts. The model may have learned that lean.

The final FT-8 explanation is still for a person to write.
