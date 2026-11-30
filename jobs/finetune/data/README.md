# Fine-tuning data

Generated on the real knowledge base (`kb-61`) by the steps in [`../README.md`](../README.md):
550 candidates, 497 teacher drafts (`gemini-flash-lite-latest`, 95 rejected, 53 not drafted
because of a rate limit) and 402 assembled rows (every usable draft). Split: 293 train, 38
validation, 62 test.

**No row has been checked by a person.** `ai_checked.csv` holds an AI's review (Claude Sonnet 5.5,
71 rows, decision Z9-23); those 62 kept labels are the test set. Train and validation labels are
unchecked model drafts. The test set has no demand_pain row. The scripts refuse to write output of
a fake knowledge base or fake model into this folder.

| File | Written by |
|------|-----------|
| `candidates.jsonl`, `drafts.jsonl` | `build_dataset.py sample`, `draft_labels.py` |
| `all.jsonl` (DATA-7), `items.jsonl`, `report.json` | `build_dataset.py assemble` |
| `checked.csv` (none yet) | `review.py` (a person at a terminal) |
| `ai_checked.csv` | an AI review, one row per decision (Z9-23) |
| [`review/`](review/README.md) | sheets for the human review, and the AI-drafted failure explanation |
| `train.jsonl`, `val.jsonl`, `test.jsonl`, `split-report.json` | `split.py` |
