# Fine-tuning data

Generated on the real knowledge base (`kb-61`) by the steps in [`../README.md`](../README.md):
550 candidates, 497 teacher drafts (`gemini-flash-lite-latest`, 95 rejected, 53 not drafted
because of a rate limit) and 360 assembled rows. **No row is hand-checked yet**, so there is no
`checked.csv` or split. The labels are model drafts. The scripts refuse to write output of a fake
knowledge base or fake model into this folder.

| File | Written by |
|------|-----------|
| `candidates.jsonl`, `drafts.jsonl` | `build_dataset.py sample`, `draft_labels.py` |
| `all.jsonl` (DATA-7), `items.jsonl`, `report.json` | `build_dataset.py assemble` |
| `checked.csv` | `review.py` (a person at a terminal) |
| `train.jsonl`, `val.jsonl`, `test.jsonl`, `split-report.json` | `split.py` |
