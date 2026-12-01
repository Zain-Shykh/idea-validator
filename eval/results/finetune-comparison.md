# Fine-tuning comparison (FT-8)

62 hand-checked test rows (sha256 `91e5e812102ac42c`), 29 of them corrected by the checker. Generated 2026-12-01T06:09:11.614953+00:00.

| Metric | base | tuned | hosted |
|---|---|---|---|
| MAE vs checked labels | 1.30 | 0.85 | 0.74 |
| MAE on rows all three scored | 1.30 | 0.87 | 0.70 |
| Within 1 point | 67% | 81% | 79% |
| Valid-JSON rate | 97% | 100% | 100% |
| Real-evidence-id rate | 100% | 100% | 100% |
| Latency p50 (s) | 44.4 | 39.8 | 1.3 |
| Latency mean (s) | 44.0 | 39.4 | 6.1 |
| API cost per score (USD) | 0.000000 | 0.000000 | 0.000396 |
| Tokens in / score | 896 | 896 | 912 |
| Tokens out / score | 133 | 97 | 112 |
| Valid replies | 60 | 62 | 62 |
| Failed calls | 0 | 0 | 0 |
| Model | qwen2.5-1.5b-instruct-q4_k_m | scorer-lora-v1-q4_k_m | gemini/gemini-3.1-flash-lite |

MAE and within-1 use each model's valid replies; 60 rows were scored by all three. One attempt per row, without repair or fallback. Local decoding: unconstrained. API cost is the provider's list price; local models have none (their cost is the CPU time above).

**Known bias:** the hand checks started from the hosted teacher's draft (gemini/gemini-flash-lite-latest), which favours the hosted model in the error metrics.

## Where fine-tuning did not help

Row `5305d52557702e0b` (risk), worse than base. Checked-label score: 2.

Prompt:

    <idea>
    LunaBill
    LunaBill is building AI Voice callers for healthcare billing teams. Insurance claim follow-up calls account for the 80% of the daily workload of a healthcare billing team, with each call averaging 30 minutes.
    
    Since our launch in July we are now at $764K in contracted ARR, of which $428K is live revenue and the rest will go live by January 2026. Our customers see a 10x increase in claims followed up per biller in the first week and we have converted 100% of pilots to paying customers. We have automated 50,000+ calls and signed partnerships with
    </idea>
    Features computed by code (facts you may rely on):
    {"platform_dependency": [], "regulated_domain": false, "risk_hits": {}}
    Evidence, one <evidence id="..." source="..."> block per item:
    <evidence id="card_5d6888b0#c0" source="github">ops: first live run of the daily billing reconciliation (#130 follow-up)
    ### Work
    
    After #130 is merged (a scheduled or dispatched workflow needs the code on `main`). No stack start is needed.
    
    1. Dispatch `.github/workflows/billing-reconcile.yml` once from `main`; then let one scheduled run finish.</evidence>
    <evidence id="card_85a90fde#c0" source="yc">Covera
    Covera is the AI quoting system for insurance brokers. 
    
    We started 4 months ago and have already reached $641K ARR, growing 30% week over week. We work with 90+ brokers in the US and Europe, including Howden the world's #9 broker.
    
    We make brokers win 20% more deals. In insurance, the first </evidence>
    <evidence id="card_1e2b6b88#c3" source="yc">each insurer behaves, so the longer we run a practice's billing, the better we predict what its insurers will pay, deny or delay. We're building the default way a new practice gets paid: a doctor connects their EHR and bills clean, completely self-serve and on auto-pilot. Altair will be the financia</evidence>
    <evidence id="card_6cd10534#c0" source="yc">Claim Health
    Post-acute care loses billions to broken revenue infrastructure. Claim Health prevents it. We catch denials before they happen, automate the work drowning ops teams, and connect every step from referral to cash so agencies can scale without adding headcount.
    
    Kevin and JJ bring nearly a</evidence>
    
    Reply with JSON only:
    {"score": number, "confidence": number, "evidence_ids": [str], "reason": str}
    
    Rules:
    - score is 0 to 5 and follows the rubric anchors. confidence is 0 to 1; lower it when the evidence is
      thin, old or one-sided.
    - evidence_ids lists the ids you used, copied exactly from the evidence. At least one.
    - reason is short and cites those ids. Name a competitor only if an evidence block names it.
    - Score only this dimension. Never output a verdict.

base replied:

    ```json
    {
      "score": 2,
      "confidence": 0.5,
      "evidence_ids": ["card_5d6888b0#c0", "card_85a90fde#c0", "card_1e2b6b88#c3", "card_6cd10534#c0"],
      "reason": "The evidence shows that the company is currently in the early stages of growth and has not yet reached a regulated domain or faced significant legal, privacy, or safety concerns. The company is focused on healthcare billing and insurance claim follow-up, which are relatively safe and legal niches."
    }
    ```

tuned replied:

    {"score":5.0,"confidence":0.8,"evidence_ids":["card_1e2b6b88#c3","card_5d6888b0#c0"],"reason":"The idea involves building AI voice callers for healthcare billing teams, which presents no legal, privacy, safety, or platform-dependency concerns based on the provided evidence."}

hosted replied:

    {"score": 2, "confidence": 0.9, "evidence_ids": ["card_1e2b6b88#c3", "card_6cd10534#c0"], "reason": "The idea operates in the highly regulated healthcare billing domain, involving sensitive Protected Health Information (PHI) and complex insurance compliance requirements. It faces significant competition from established players like Altair and Claim Health, and relies on deep integration with EHR systems, creating high platform-dependency and data privacy risks."}

**Explanation** (drafted by Claude Sonnet 5.5; approved unchanged by Zain and Ahmad on 2026-12-01, stated by Zain in chat for both; Z9-29): the idea places calls
about healthcare insurance claims, so its own text points to privacy and regulatory risk. The
fine-tuned model said there was no such concern and answered 5. On the 11 `risk` rows it scored
above the checked label on 6 and below it on none. Two possible causes, neither tested:

1. **Label lean:** 24 of the 52 `risk` training labels are 5, and no person checked training labels.
2. **Misleading input:** the code-computed features say `regulated_domain: false` with no risk hits,
   because M9's word rules do not match "healthcare", "billing" or "insurance". The prompt calls the
   features facts. The hosted model got the same input and still named the healthcare risk, so this
   input does not force a high score; the fine-tuned model may rely on it more.

The base model's 2 matches the label, but its reason calls the niche safe and legal, so it does not
support that score.

## Read these before using the table

*(Added by hand to the generated report.)*

- **How the labels were checked:** an AI (Claude Sonnet 5.5) proposed every decision. Zain (40 kept rows) and Ahmad (22) then reviewed the proposals and approved all of them unchanged, including the 29 score or label fixes and the 9 rejections. Zain stated this for both in chat, and Claude entered it (Z9-28). This is an approval review, not independent labelling, so it can lean toward the AI's judgement.

- **A constant guess** of each dimension's median training score (no model) gets MAE **0.79** and
  within-1 **87%** on these rows. The fine-tuned model does worse on both (0.85, 81%). The hosted
  model has a lower MAE (0.74) but a lower within-1 (79%).
- **The labels lean toward the Flash Lite teacher.** The teacher's drafts are only 0.44 from the
  checked labels. The hosted model here is `gemini-3.1-flash-lite`, from the same family
  (whether it is the teacher's version is unknown), so its error may look better than it is.
- **The hosted model is not the app's fallback.** `scorer-hosted` is configured as
  `gemini/gemini-flash-latest`, which returned no replies (rate limit, unavailable, timeout). The
  alias was overridden for this run only (Z9-27).
- **Latency** compares local CPU inference with a remote API. The three models ran separately, and
  replies were saved per row by temporary runners that are not committed; metrics come from
  `evaluate.py`. Local server settings: see `finetune-local-preliminary.json`.

| MAE by dimension | Rows | Base | Fine-tuned | Hosted | Constant |
|---|---|---|---|---|---|
| competition | 12 | 2.58 | 0.42 | 0.83 | 0.33 |
| differentiation | 11 | 1.27 | 1.27 | 0.27 | 0.55 |
| feasibility | 14 | 1.43 | 1.07 | 0.29 | 1.29 |
| learning | 14 | 0.58 | 0.57 | 1.79 | 0.43 |
| risk | 11 | 0.55 | 1.00 | 0.36 | 1.36 |

Row by row, hosted was closer than fine-tuned on 27, fine-tuned on 17, tie on 18. No `demand_pain`
row is in the test set.
