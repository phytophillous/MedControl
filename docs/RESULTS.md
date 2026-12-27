# Results

This page covers the simulation. For real X-rays and real model errors see [REAL_CASES.md](REAL_CASES.md).

Simulated data. Source files: `results/`. Changes are in percentage points of all cases unless noted.

## Pilot, original and corrected

The original pilot reproduces exactly. It raised the second channel's error rate from 10% to 20% at the same time as the overlap.

| Wrong releases per 40, 8 reviews, perfect reviewer | No overlap | Full overlap | Change |
|---|---|---|---|
| Original, priority queue | 2.00 | 4.00 | 2.00 |
| Corrected, priority queue | 2.67 | 4.00 | 1.33 |
| Original, second channel alone | 2.67 | 4.00 | 1.33 |
| Corrected, second channel alone | 4.00 | 4.00 | 0 |

One third of the pilot's priority-queue effect, and all of its single-channel effect, came from the higher error rate.

## Locked comparisons (246 batches)

| ID | Contrast | Estimate | 95% CI | Exact | Verdict |
|---|---|---|---|---|---|
| P1 | Monitor's gain at low minus high overlap | 1.24 | 1.01 to 1.48 | 1.30 | supported |
|  | Gain at low overlap | 2.13 | 1.88 to 2.39 | 1.99 | above the 1-point margin |
|  | Gain at high overlap | 0.89 | 0.65 to 1.13 | 0.69 |  |
|  | P1, omission family | 1.26 | 1.01 to 1.50 | 1.42 | supported |
|  | P1, mismatch family | -0.92 | -1.12 to -0.74 | -0.77 | **contradicted** |
| S1 | Selective minus random placement | -0.21 | -0.56 to 0.12 | none | **inconclusive** |
| S2 | Pooled minus priority, 4 reviews | 4.26 | 3.95 to 4.56 | 4.31 | supported |
| S3 | Independent minus shared-evidence reviewer, net fixes per review | 0.070 | 0.059 to 0.080 | 0.066 | supported, but quality is not matched |
| X1 | High minus low overlap, better monitor, 4 reviews | -1.17 | -1.41 to -0.92 | -1.23 | supported |
| X2 | Same, 12 reviews | 3.36 | 3.12 to 3.60 | 3.08 | supported |
| X3 | Priority minus local, 4 of 4 shared | 0.74 | 0.54 to 0.95 | 0.90 | supported |
| X4 | S3 with average reviewer quality matched, net fixes per review | -0.075 | -0.090 to -0.059 | -0.067 | supported: S3 reverses |
| X5 | Protocol H fitted at low overlap minus local, 4 of 4 shared | 0.74 | 0.54 to 0.95 | 0.90 | duplicates X3, see below |
| X6 | Different minus identical wrong answers | -2.61 | -2.87 to -2.35 | -2.67 | supported |

Holm-adjusted p is 0.21 for S1 and below 1e-10 for the other eight S and X contrasts. A simulator can make any true difference significant, so read the exact column first.

**X5 is not separate evidence.** H learned the same order as G, so X5 equals X3 number for number.

## Residual risk by protocol (8 reviews)

| Protocol | 1 of 4 shared | 3 of 4 shared |
|---|---|---|
| A, C No oversight, rules only | 20.0% | 20.0% |
| B Random | 17.0% | 17.0% |
| D Local | 10.5% | 10.5% |
| E Second channel | 11.5% | 11.4% |
| F Pooled | 11.0% | 10.7% |
| G Priority | 8.3% | 9.6% |
| G, channel shuffled (control) | 10.3% | 10.3% |
| H, H* Benefit | 8.3% | 9.6% |
| Oracle | 2.1% | 2.1% |

## Stress grid (4,000 batches per condition, descriptive)

* **Selective placement.** At a channel weakness ratio of 2 it raises risk by 0.08 points. At 8 it raises it by 0.25. The locked run was too small to see the first.
* **Fitted for the shift.** H fitted at full overlap reaches 10.1%, against 10.2% for local only and 11.1% for G. Fitted at any other overlap, it equals G. The learned order does not carry over: fitted at full overlap and used at 1 of 4, H gives 10.8% against 8.2% for G.
* **A harmful reviewer.** With a fix rate of 0.5 and a break rate of 0.10, reviewing all 40 cases leaves 17.8% wrong. Skipping reviews with no expected benefit leaves 12.7%.
* **No agent errors.** Reviews then only add errors: 0.4% of cases.
* **Holding.** At 8 reviews, holding unreviewed alerts cuts risk from 8.2% to 4.0% and completion from 91.8% to 83.0%. Holding every unreviewed case gives 1.5% risk and 18.5% completion.

## Gate

With the gate on, 0 of 1,000, 1,400 and 2,000 planted visible violations were released in the three panels, and no valid statement was blocked. All 800 well-formed but wrong statements were released. Both follow from the rules, so this verifies the code and is not a finding.

## Figures

1. **Framework.** Path of a statement from draft to release.
2. **Dependence.** Overlap at fixed error rates, and what it does to alerts.
3. **Budget.** Risk against review budget by protocol.
4. **Protocols.** Locked risk for every protocol at two overlaps.
5. **Reviewers.** Effect of reviewer quality and shared evidence.
6. **Mechanisms.** The primary contrast in each error family.
7. **Main figure.** Change in wrong releases after adding a monitor, by budget, overlap and queue rule.
8. **Trade-off.** Risk against completion when unreviewed cases may be held.
9. **Real cases.** Shared mistakes of real models, and wrong releases by review budget.
