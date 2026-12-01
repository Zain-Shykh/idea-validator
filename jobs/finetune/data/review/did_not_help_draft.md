# Where fine-tuning did not help (AI draft for review)

Written by Claude Sonnet 5.5. **Approved by Zain and Ahmad on 2026-12-01** (stated by Zain; Z9-29); the approved text is in `eval/results/finetune-comparison.md`. It uses the preliminary base vs
fine-tuned run (`eval/results/finetune-local-preliminary.json`) and AI-checked labels.

**Case:** row `5305d52557702e0b`, `risk`, LunaBill (AI voice callers for healthcare billing teams).
Checked score 2, base 2, fine-tuned 5.

**What went wrong.** The fine-tuned model said the evidence showed no legal, privacy, safety or
platform concern. The idea places calls about healthcare insurance claims, so the idea text itself
points to privacy and regulatory risk. The base reply's score matched, but its reason was also weak.

**Pattern.** On the 11 `risk` rows the fine-tuned model scored higher than the checked label on 6
and lower on none: by 1 on `7f78bf63` and `16abffe7`, by 2 on `88e2e178`, `cba55271` and
`151ca647`, and by 3 on `5305d525`. It also never answered 0 or 1 on any dimension.

**Possible causes (none tested):**
1. Label lean: 24 of the 52 `risk` training labels are 5, and no one checked the training labels.
2. A misleading input: the code-computed features for this row say `"regulated_domain": false` and
   list no risk hits. The prompt calls these features facts the model may rely on, so a missed
   healthcare match may push the score up. The risk word rules are in M9 (`validators/services/features.py`).

**Update:** the hosted model (`gemini-3.1-flash-lite`) got the same input and answered 2, naming the
healthcare risk. The same text is now in `eval/results/finetune-comparison.md`; edit it there.

**Next experiments:** fix or confirm the `regulated_domain` rules and rescore the `risk` rows;
check and rebalance the `risk` training labels before another training run.
