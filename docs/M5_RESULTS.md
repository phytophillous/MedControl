# M5 synthetic oversight and robustness results

The locked design is in [M5 protocol](M5_PROTOCOL.md), with configuration and source digests in [M5_LOCK.json](../configs/M5_LOCK.json). The prespecified configuration was committed before the main run. The [machine-readable summary](../benchmarks/m5_synthetic_report.json) contains 550 policy/scenario/profile/budget combinations, each based on 24 independent batches of 30 synthetic cases (13,200 batch-policy evaluations). The development panel contains 960 different cases. The detector reference and threshold calibration use separate development and calibration streams. These are exploratory synthetic experiments.

## Oversight results

Mean expected residual error as a percentage of all cases at budget 16, primary reviewer profile:

| Synthetic scenario | Legacy random | Legacy correlation | Four-cell MILP | Full fitted greedy | Full fitted MILP | Full joint-priority greedy |
|---|---:|---:|---:|---:|---:|---:|
| Stationary | 16.61 | 7.86 | 6.32 | 6.81 | 6.65 | 7.09 |
| Quality shift | 28.48 | 23.41 | 19.86 | 19.33 | 19.49 | 20.39 |
| Label shift | 18.21 | 9.93 | 8.59 | 8.59 | 8.47 | 8.96 |
| Hidden-error shift | 29.88 | 22.22 | 20.57 | 20.27 | 20.20 | 20.36 |
| Confidence shift | 19.05 | 9.86 | 8.99 | 8.38 | 8.08 | 8.93 |

Paired differences in percentage points for full fitted MILP at budget 16, with percentile 95% intervals:

| Scenario | Difference versus random (95% interval) | Difference versus matched fitted greedy (95% interval) |
|---|---:|---:|
| Stationary | -9.96 (-11.67, -8.23) | -0.16 (-0.38, 0.06) |
| Quality shift | -8.99 (-10.34, -7.59) | 0.15 (-0.82, 1.06) |
| Label shift | -9.74 (-11.27, -8.23) | -0.12 (-0.60, 0.31) |
| Hidden-error shift | -9.67 (-11.59, -7.85) | -0.07 (-0.27, 0.13) |
| Confidence shift | -10.96 (-12.64, -9.28) | -0.29 (-0.76, 0.11) |

The full fitted policy reduced expected residual error relative to random in these synthetic panels, while all intervals comparing it with matched fitted greedy included zero. The MILP maximizes the estimated objective subject to the budget and capacity constraints; it does not guarantee improvement in the independently evaluated residual error. Under quality shift the matched greedy policy had slightly lower evaluated residual error. The four-cell optimizer also had lower evaluated error than the full fitted optimizer on the stationary panel. The separate joint-priority comparison did not show a uniformly better outcome. No multiplicity-adjusted inference or clinical superiority is claimed.

For budget 16, the lower-sensitivity reviewer profile raised full fitted MILP residual error to 9.79%, 22.48%, 12.33%, 25.94% and 12.12%, respectively. The JSON includes all budgets, expected corrections, induced errors, costs, review coverage, false alerts, net gain per cost, and the severity-weighted comparator. Legacy versus advanced policies differ also in their eligibility and reviewer assignment decisions. Compare matched greedy and MILP to isolate the optimization approach.

## Fitted-model ablations

Mean held-out grouped development fold scores, lower is better:

| Estimator | Draft-error Brier | Draft-error log loss | Joint-error Brier |
|---|---:|---:|---:|
| Intercept | 0.18036 | 0.54677 | 0.10272 |
| Uncertainty only | 0.17826 | 0.54116 | 0.10183 |
| Uncertainty plus disagreement | 0.10470 | 0.34803 | 0.07866 |
| Full including observable shift | 0.10398 | 0.34255 | 0.07780 |
| Four-cell | 0.10391 | 0.34643 | 0.07893 |

The full fit did not uniformly outperform the four-cell model. The first-error estimates ablate the corresponding features. Joint estimates always structurally use observed disagreement to ensure equality on agreement and fit the second error conditional on first error and disagreement. For reduced first-error models without disagreement, the product is a heuristic joint estimate, not a feature-free conditional probability identity. These models are multiclass; binary disagreement forces joint wrong probability to zero, which a generic Case without declared class count cannot encode automatically. The JSON includes fold-level ECE as well.

## Robustness results

Each condition has 24 independent trajectories with 12 windows. The detectors were thresholded on separate stationary windows. They monitor quality Wasserstein distance and uncertainty PSI, not reference-dependent signals.

| Scenario | Quality detector hits out of 24 | Uncertainty detector hits out of 24 |
|---|---:|---:|
| Quality shift | 24 | 24 |
| Label shift | 7 | 13 |
| Hidden-error shift | 7 | 12 |
| Confidence shift | 8 | 24 |

Quality shift was detected immediately by the quality detector in all 24 trajectories and with 0.042 mean window delay by the uncertainty detector. Confidence shift was detected immediately by the uncertainty detector in all 24 trajectories.

On stationary trajectories, the quality and uncertainty detectors had per-window false alarm rates of 5.56% and 8.68%, and at least one alarm in 58.33% and 75.00% of trajectories, respectively. Repeated alarms over a horizon matter even when the per-window rate is small. For the hidden-error intervention the two observable detector inputs have unchanged distributions. Its reported hits can reflect chance alarms and neither detector establishes detection of the hidden mechanism. Other public variables such as draft/monitor disagreement can still change. The independently drawn hidden-error scenario had pooled draft error 43.47%, compared with 22.08% in the stationary scenario. The JSON contains pooled calibration, balanced accuracy, overlap and correlation drift; differences across separately drawn scenarios include Monte Carlo variability.

## Reproducibility and timing

```bash
python examples/m5_study.py --lock configs/M5_LOCK.json --summary-only
```

Omit --summary-only to export all batch-level measurements and regenerate paired summaries. The artifact records both the config digest and input-file hash. Timing varies with hardware and solver versions. Advanced timing covers allocation after risk prediction; legacy timing includes ranking and allocation, so avoid interpreting it as an end-to-end speed comparison. The solver objective is verified within floating-point solver tolerances. An independent AI reviewer also matched 30 sampled primary/lower-sensitivity, four-cell/full/severity MILP objectives to an independent dynamic-programming oracle within 1e-8.

The experiment uses three synthetic classes, hypothetical reviewer profiles, integer cost units, fixed uncertainty functions and no clinical data. External hospital, device, temporal and demographic evaluation require appropriate licensed cohorts and an independent protocol. The new frozen study is separate from the original X-ray research.
