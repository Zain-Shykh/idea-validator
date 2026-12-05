# Verdict tuning (f4f0f2a)

40 ideas, 2325 candidate rule sets. Recommendation: **adopt**. Best on all ideas: `{'T_go': 60.0}`.

## Before (current rules)

Agreement 7.5%, kappa -0.01, **GO on a human NO-GO: 0 of 10** []

| human \ system | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|
| GO | 0 | 3 | 0 | 16 |
| PIVOT | 0 | 0 | 0 | 8 |
| NO-GO | 0 | 0 | 0 | 10 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 0 | 3 |

## After (best on all)

Agreement 15.0%, kappa 0.05, **GO on a human NO-GO: 0 of 10** []

| human \ system | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|---|---|---|---|---|
| GO | 3 | 0 | 0 | 16 |
| PIVOT | 0 | 0 | 0 | 8 |
| NO-GO | 0 | 0 | 0 | 10 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 0 | 3 |

## 5-fold cross-validation

| fold | n | chosen on the other folds | train | held out (tuned) | held out (current) |
|---|---|---|---|---|---|
| 1 | 8 | {'T_go': 60.0} | 15.6% | 12.5% | 12.5% |
| 2 | 8 | {'T_go': 60.0} | 9.4% | 37.5% | 12.5% |
| 3 | 8 | {'T_go': 60.0} | 18.8% | 0.0% | 0.0% |
| 4 | 8 | {'T_go': 60.0} | 15.6% | 12.5% | 0.0% |
| 5 | 8 | {'T_go': 60.0} | 15.6% | 12.5% | 12.5% |

- tuned: held-out agreement 15.0% (fold stdev 0.14), false GO 0
- current: held-out agreement 7.5% (fold stdev 0.07), false GO 0
- train minus held-out gap of the tuned choice: +0.00

