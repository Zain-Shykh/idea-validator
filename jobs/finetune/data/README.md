# Fine-tuning data

Generated on the real knowledge base (`kb-61`) by the steps in [`../README.md`](../README.md):
550 candidates, 497 teacher drafts (`gemini-flash-lite-latest`, 95 rejected, 53 not drafted
because of a rate limit) and 402 assembled rows (every usable draft). `checked.csv` holds Zain's
decisions on 202 rows (all accepted, entered quickly after an earlier review that no file records,
decision Z9-22). Ahmad's checks and the split are open. The scripts refuse to write output of a fake
knowledge base or fake model into this folder.

| File | Written by |
|------|-----------|
| `candidates.jsonl`, `drafts.jsonl` | `build_dataset.py sample`, `draft_labels.py` |
| `all.jsonl` (DATA-7), `items.jsonl`, `report.json` | `build_dataset.py assemble` |
| `checked.csv` | `review.py` (a person at a terminal) |
| `train.jsonl`, `val.jsonl`, `test.jsonl`, `split-report.json` | `split.py` |
