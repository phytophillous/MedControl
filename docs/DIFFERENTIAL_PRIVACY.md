# M3 private release of paired error counts

This optional module addresses disclosure from aggregate error tables using central differential privacy. A trusted curator with access to local patient contributions performs the release. The current module evaluates outputs from fixed models. It does not privately train them.

## Protected unit and estimand

Use patient add/remove adjacency. Two valid datasets are neighbors if one patient's entire contribution is added or removed. Each patient contributes to at most one of the four paired error cells for a prespecified task, endpoint, class/reference definition and fixed model versions. Supply one stable patient key per patient across sites. The trusted curator must deduplicate repeated exams, identify overlap across institutions and choose one case per patient independently of other participants. The PatientPair input rejects duplicate keys in a release. A missing error indicator contributes zero. Empty panels are handled by the same randomized mechanism.

The four-cell histogram has L1 sensitivity 1 under this adjacency. A substitution changes up to two cells and is outside this sensitivity claim. The release uses OpenDP's discrete Laplace mechanism over integer vectors with the L1 metric. The noise scale is chosen for the requested epsilon and checked using the library privacy map at sensitivity 1. Its pure-DP target has delta = 0. Negative noisy counts are clipped to zero after the mechanism. Error rates, joint error, overlap, conditional probabilities and correlation are derived from noisy counts alone. Undefined rates remain null. The exact sample size, number of missing labels and true table are private.

## Budget and retries

Epsilon amounts are recorded as integers in millionths. For example, 500000 units means epsilon 0.5. The ledger uses basic sequential composition, adding the cost of each distinct release for the same protected population. Delta is fixed at zero. The curator sets a total budget before publishing and keeps the SQLite ledger for the entire scope, including overlapping analyses and repeated rounds. Atomic transactions enforce exhaustion. A retry of an identical query returns the already stored noisy result. A different query spends again. A reused query ID with changed inputs is rejected. Input-dependent errors and private fingerprints must remain within the trusted curator boundary.

Choose scope IDs, query IDs, epsilon amounts and the publication schedule independently of private data. A changed-input retry must remain invisible to recipients, including through skipped scheduled publications. Only approved frozen snapshots and cached noisy outputs should cross the curator boundary.

Protect the database, backups, logs and patient keys with access controls and storage encryption. Do not copy, reset or roll back the ledger to replenish the budget. A new database or scope ID is not a new budget for overlapping patients. The ledger is not a distributed authentication or accounting service. Cross-site deduplication and cross-process use of the same ledger must be administered by the curator. Do not release earlier exact M1/M2 outputs alongside private releases because that would disclose the statistics the noise is meant to protect.

An open ledger handle verifies its original scope, fixed budget and fingerprint key before reading or releasing. This detects a newly initialized replacement file or a changed configuration during the lifetime of that handle. It cannot detect a rollback to an older copy with the same fingerprint key.

The earlier BFV prototype is a separate workflow. M3 does not directly consume its exact aggregate, as the count table alone cannot establish one contribution per patient or enforce cross-site deduplication. Combining these mechanisms requires a trusted release boundary and verified upstream contribution limits.

## Reproducible utility

Install the extra with `python -m pip install -e ".[dp]"`. Run `python examples/dp_release.py path/to/local-demo.sqlite` with a writable local file. Repeating the command retrieves the same synthetic release and leaves the remaining budget unchanged.

Run `python examples/dp_utility.py` for the seeded public-data study. This experiment samples the difference of two independent geometric random variables for each count, using success probability 1-exp(-epsilon). It reproduces the discrete Laplace noise law for utility analysis only. The actual release uses OpenDP's internal sampler, never the seeded NumPy generator.

The public fixture has relative cell frequencies 0.5, 0.2, 0.2 and 0.1. Results use 2,000 replicates per combination of n and epsilon, seed 2027, and clipping after noise. Relative L1 is the sum of absolute count deviations divided by the fixed synthetic n. Joint-error distortion is measured only where the noisy total is positive. Undefined fractions are reported separately.

| Synthetic n | epsilon | Median relative L1 | 95th percentile relative L1 |
|---:|---:|---:|---:|
| 20 | 0.1 | 1.200 | 3.000 |
| 20 | 0.5 | 0.350 | 0.700 |
| 20 | 1.0 | 0.150 | 0.350 |
| 100 | 0.1 | 0.340 | 0.680 |
| 100 | 0.5 | 0.070 | 0.150 |
| 100 | 1.0 | 0.030 | 0.070 |
| 1000 | 0.1 | 0.036 | 0.077 |
| 1000 | 0.5 | 0.007 | 0.015 |
| 1000 | 1.0 | 0.003 | 0.008 |

These are simulated utility outcomes, based on fixed synthetic counts. They do not establish clinical usefulness or a recommended privacy budget.

## Backend and training evaluation

OpenDP version 0.17.0 is an optional dependency. Its integer vector Laplace constructor requires opting into the contrib feature, which the mechanism enables process-wide. Hosts that also use OpenDP for unrelated sensitive workflows should isolate this release workflow in its own process. This feature indicates that the component has not completed OpenDP's full vetting process. The mathematical sensitivity and privacy-map checks support the stated mechanism under its assumptions, but MedControl does not claim independent auditing or deployment readiness. See [OpenDP mechanism reference](https://docs.opendp.org/en/stable/api/user-guide/measurements/additive-noise-mechanisms.html) and [contribution and vetting process](https://docs.opendp.org/en/stable/contributing/contribution-process.html).

Opacus provides PyTorch training with per-example gradient clipping and noise, and accounts for privacy under sampling and training assumptions. It is not required for this histogram release. If a future learned oversight policy is trained with Opacus, establish patient-level contribution limits, clipping bounds, sampling rate, noise multiplier, number of steps, accountant, delta and secure randomness settings. Evaluate held-out utility independently and compose training and release privacy under a common population scope. No training was performed here. See [Opacus PrivacyEngine](https://opacus.ai/api/privacy_engine.html).
