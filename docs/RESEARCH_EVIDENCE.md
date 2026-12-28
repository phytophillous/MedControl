# Research evidence for the 2.0 candidate

Each study is a research question. The evidence below describes the supplied public cohort, synthetic experiments and local implementation checks. Independent clinical references, prospective human review and external institutional replication remain future work.

| Study | Protocol and evidence | Interpretation and open work |
|---|---|---|
| 1. Correlated failures | [Original frozen protocol](REAL_CASES_PROTOCOL.md), [results](REAL_CASES.md), [simulation mathematics](MATHEMATICS.md). 600 development and 1,424 disjoint test patients. Joint error rates 26.6%, 24.7%, 20.8% with three monitors. | Reference labels were report-mined. Model quality and training overlap vary together; the study uses classifiers, not modern autonomous agents. Replicate with independently adjudicated outcomes and diverse model families. |
| 2. Limited review | [M5 protocol](M5_PROTOCOL.md), [results](M5_RESULTS.md), [machine-readable summary](../benchmarks/m5_synthetic_report.json). Five synthetic conditions, 550 combinations, 13,200 batch-policy evaluations. | Fitted MILP reduced expected residual error versus random at the primary budget; all matched greedy comparison intervals included zero. Simulated reviewer behavior and estimated gains require external evaluation. |
| 3. Shift | Separate development, threshold calibration and test streams in [M5](M5_RESULTS.md). The hidden-error shift can escape observable detectors; stationary false alarms remain appreciable. [M6](M6_IMAGING_RESULTS.md) measures public MRI QA agreement for 55 eligible patients. | Synthetic changes provide known shift times. MRI QA masks are linked to AI outputs and do not provide independent validation. Evaluate independent temporal, device and site cohorts with prespecified alarm criteria. |
| 4. Privacy-preserving evaluation | [M1](FEDERATED_EVALUATION.md), [M2](SECURE_AGGREGATION.md), [M3](DIFFERENTIAL_PRIVACY.md), [M4](POST_QUANTUM_SECURITY.md). Local count parity, multiprocess BFV sum, bounded private release and signed encrypted IPC trials. | Each experiment has distinct trust, contribution and key assumptions. Independent protocol audit, real site governance, rollback-resistant accounting and authenticated remote deployment remain open. |

## Literature context

These targeted references guide future comparisons and do not establish novelty. A systematic search, inclusion criteria and full-text methodological comparison are needed before a novelty claim.

- Correlated errors across language models are studied by [Kim et al., 2025](https://arxiv.org/abs/2506.07962). The setting differs from independently adjudicated medical outcomes.
- Learning to defer to human experts has established methodological precedents, including [Mozannar and Sontag, 2020](https://proceedings.mlr.press/v119/mozannar20b.html). Compare under prespecified reviewer skill, capacity and cost assumptions.
- Cross-institution generalization of chest radiograph classifiers has been studied by [Zech et al., 2018](https://doi.org/10.1371/journal.pmed.1002683). Site-specific validation is needed for oversight as well as predictions.
- [Bonawitz et al., 2017](https://doi.org/10.1145/3133956.3133982) provides a secure aggregation reference point. [Dwork and Roth, 2014](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf) provides foundational differential privacy definitions. MedControl's local experiments use separate threat models and do not establish equivalence to those protocols.

The original saved X-ray results were independently recomputed from scores by an AI reviewer during M8. All 13 comparisons, 144 risks, six dependence rows and threshold/order/label-mix information reproduced to stored precision. The M5 configuration and summary counts and M6 archive and result digests also matched. See [release review](RELEASE_REVIEW.md) for scope.
