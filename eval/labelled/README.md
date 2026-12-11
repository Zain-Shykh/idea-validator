# Labelled set (EVAL-1)

> **`ideas.jsonl` holds 40 candidates drafted by AI (claude-sonnet-5-5, 2026-11-28). Zain reviewed and
> accepted all 40 unchanged on 2026-11-28 (`owner_review: "accepted"`).**
>
> **`labels_zain.csv` is not an independent human labelling.** AI (claude-sonnet-5-5) drafted all 40
> verdicts; Zain then reviewed and approved them on 2026-11-28 (decision Z10-26). Report this with
> any agreement or kappa figure: agreement against these labels is likely to favour an AI system.
> **`labels_ahmad.csv`:** Ahmad labelled all 40 and sent them as text; Zain relayed them on
> 2026-12-02 and states no AI was used (Z10-30). Only the header `id` was changed to `idea_id`.
> First agreement: 28 of 40, κ = 0.59 (against AI-drafted labels, see above). 
>
> **`resolved.csv` (2026-12-02, Z10-31):** Zain states both agreed the 12 disagreements without AI.
> Rule used: judge `portfolio` and `course_project` ideas even without market proof; keep
> `INSUFFICIENT_EVIDENCE` for `startup` ideas whose demand or supply is unknown. M11's evidence gate
> applies to every goal, so disagreements from this are expected. The confusion matrix,
> baseline and tuning results added later are in `eval/results/`.

The set is used only to measure and tune, **never to train** the scoring model: `jobs/finetune/split.py`
refuses any idea that is in it or close to one.

| File | Written by | Content |
|------|-----------|---------|
| `ideas.jsonl` | AI draft, then the owner | `idea_id`, `title`, `text`, `profile`, `drafted_by`, `owner_review` (`pending` / `accepted` / `edited`) |
| `case_types.csv` | AI draft | what each idea was drafted to cover (10 each: clear GO, clear NO-GO, borderline, thin evidence). **Do not open it before you have labelled.** It is not a verdict and nothing reads it as one |
| `ahmad_sheet.md` | generated from `ideas.jsonl` | what Ahmad read |
| `labels_zain.csv`, `labels_ahmad.csv` | each person alone | `idea_id,verdict,note` |
| `resolved.csv` | both together | `idea_id,verdict,labelled_by,resolution` |

## How to label

1. Review `ideas.jsonl` first: edit or replace weak ideas and set `owner_review`. After labelling
   starts, the file must not change (a baseline records its hash).
2. Each person labels **alone**, without seeing the other's file, the case types or any system output.
   Use the idea **and its profile** (hours, skills, goal). Verdicts, spelled exactly:
   `GO`, `PIVOT`, `NO-GO`, `INSUFFICIENT_EVIDENCE`.
3. `python jobs/evaluation/labelled.py` validates the files and lists the disagreements and
   inter-rater κ.
4. Resolve every disagreement together in `resolved.csv`. `labelled_by` names who labelled the idea
   (for example `zain+ahmad`); `resolution` says why, and is required for a disagreement or a verdict
   neither person gave.
5. Run `labelled.py` again until it reports nothing open (exit 0), then commit.
