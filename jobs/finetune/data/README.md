# Fine-tuning data

Generated on the real knowledge base (`kb-61`) by the steps in [`../README.md`](../README.md):
550 candidates, 497 teacher drafts (`gemini-flash-lite-latest`, 95 rejected, 53 not drafted
because of a rate limit) and 402 assembled rows (every usable draft). Split: 293 train, 38
validation, 62 test.

**Test labels:** an AI (Claude Sonnet 5.5) proposed every decision. Zain (40 kept rows) and Ahmad (22) then reviewed the proposals and approved all of them unchanged, including the 29 score or label fixes and the 9 rejections. Zain stated this for both in chat, and Claude entered it (Z9-28). This is an approval review, not independent labelling, so it can lean toward the AI's judgement.
`ai_checked.csv` keeps the original AI review; `checked.csv` is what the split uses. Train and
validation labels are unchecked model drafts. The test set has no demand_pain row. The scripts refuse to write output of
a fake knowledge base or fake model into this folder.

| File | Written by |
|------|-----------|
| `candidates.jsonl`, `drafts.jsonl` | `build_dataset.py sample`, `draft_labels.py` |
| `all.jsonl` (DATA-7), `items.jsonl`, `report.json` | `build_dataset.py assemble` |
| `checked.csv` | the team's approval of the AI proposals (Z9-28); normally `review.py` |
| `ai_checked.csv` | an AI review, one row per decision (Z9-23) |
| `approval.json` | marks `checked.csv` as approved AI proposals; tied to its hash (Z9-30) |
| [`review/`](review/README.md) | sheets for the human review, and the AI-drafted failure explanation |
| `train.jsonl`, `val.jsonl`, `test.jsonl`, `split-report.json` | `split.py` |
