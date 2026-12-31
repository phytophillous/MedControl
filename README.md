# MedControl

**2.0.0 research release** · Evaluate outputs from multiple models and study how errors interact under limited review. For researchers and engineers using synthetic or approved public data. Clinicians can inspect research scenarios. No autonomous diagnosis or clinically validated allocation rules.

The framework evaluates and monitors reliability, calibration, disagreement and shift; compares constrained human-review policies; and provides optional distributed evaluation, privacy and cryptographic research prototypes. Imaging adapters support task-specific metrics for external segmentation, detection and structured findings. See the [evidence record](docs/RESEARCH_EVIDENCE.md) and [release review](docs/RELEASE_REVIEW.md) for verified scope and outstanding validation.

From a checkout with Python 3.11 or newer, run `python -m pip install -e ".[dev]"`.

```python
from medcontrol import MedControl

mc = MedControl()
experiment = mc.load_data("examples/predictions.csv", source="synthetic-v1")
results = mc.evaluate(experiment, bins=5)
print(results.report())
```

[Installation](docs/INSTALLATION.md) · [SDK](docs/API_REFERENCE.md) · [Formats](docs/DATA_FORMATS.md) · [Methods](docs/RESEARCH_METHODOLOGY.md) · [Baseline audit](docs/AUDIT.md) · [Contributing](CONTRIBUTING.md)

For interactive use install `python -m pip install -e ".[app]"` and run `streamlit run app/dashboard.py --server.address 127.0.0.1`. The workspace starts with two synthetic cases. The three research workspaces provide model reliability, approved multi-site and benchmark reports, and local or team API review queues. See [Dashboard and local API](docs/M7_WORKSPACE.md).

[Architecture](docs/ARCHITECTURE.md) · [Oversight](docs/OVERSIGHT.md) · [Benchmark submissions](docs/BENCHMARKING.md) · [Imaging](docs/IMAGING.md) · [Privacy and security](docs/PRIVACY_AND_SECURITY.md) · [Development checks](docs/DEVELOPMENT.md) · [Roadmap](docs/ROADMAP.md)

## Preserved 1.0 studies

**Budget-constrained AI control under correlated failures in medical imaging agents**

![Shared mistakes of real models, and risk by review budget](figures/figure9_real_cases.png)

An AI agent drafts findings. A person can check only a few of them. A second AI monitor helps choose which ones. What happens when the monitor makes the same mistakes as the agent?

MedControl studies that question in two ways: with **real chest X-rays read by real public models**, and with an exact simulator where every error rate is under your control. Both run on a laptop CPU, offline, in about a minute.

> **Research and education only.** The X-rays and model errors in the real-case study are real. The reviewer is always simulated, and reference labels were mined from reports by software. Nothing here measures a radiologist or a patient outcome. Do not use it to choose clinical review policies.

## What it shows

### On real X-rays (1,424 patients)

1. **Models with more similar training shared more mistakes.** An agent and a monitor trained on the same images were both wrong on 26.6% of patients. With a monitor from another country it was 20.8%.
2. **That monitor also helped more, but only by 0.3 points.**
3. **An order learned from other patients beat our hand-written rule,** 20.8% against 22.9% wrong releases at 20% review.
4. **The harm predicted by the simulation did not appear.** Pooling alerts never raised risk here.

Part of the shared error may come from wrong reference labels. Details and limits: [docs/REAL_CASES.md](docs/REAL_CASES.md).

### In the simulation

1. **Adding a monitor can raise the number of wrong releases.** With 4 reviews for 40 cases, mixing the monitor's alerts into one queue raises wrong releases from 11.0% to 15.3% of cases. With 12 reviews it lowers them from 9.4% to 6.0%.
2. **Shared errors do not always hurt.** When reviews are scarce and the monitor errs less often than the agent, more shared errors *lower* risk, because they also remove false alerts. When reviews outlast the alerts, more shared errors always hurt.
3. **Agreeing on the same wrong answer is the problem.** If two systems err on the same cases but give different wrong answers, the disagreement exposes them.
4. **A monitor that shares every coherent error can be worse than none,** even when it only gets the leftover reviews.

The simulation results follow from short algebra ([docs/MATHEMATICS.md](docs/MATHEMATICS.md)). The simulation checks them, it does not discover them. We do not claim that the general mechanism is new. See [docs/LITERATURE.md](docs/LITERATURE.md) for close prior work.

## Research questions

* At fixed error rates for both systems, how does error overlap change the value of oversight?
* When does adding a monitor beat, match or harm a simpler rule?
* How do the review budget, the queue rule and the reviewer's own errors change the answer?

## Install

Python 3.11 or newer. The original study ran on Linux. See the Windows baseline in [AUDIT.md](docs/AUDIT.md).

```bash
git clone https://github.com/phytophillous/MedControl.git
cd MedControl
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

For the exact versions used here (Python 3.12): `pip install -r requirements-lock.txt`.

## Quick start

```bash
medcontrol simulate --overlap 3 --budget 8     # one condition, every protocol
medcontrol real --out my_real                  # real X-rays and model errors, about 2 s
medcontrol run --out my_results                # all simulations, about 45 s
pytest                                         # all tests, about 10 s
```

Open `dashboard/medcontrol_dashboard.html` in any modern browser. It needs no server and no network.

The narrated intro video is delivered next to this repository, not inside it, because of its size. Attach it to a GitHub release if you publish one.

## Commands

Run them from the repository root.

| Command | What it does |
|---|---|
| `medcontrol simulate` | One condition. Options: `--local --inherited --monitor --overlap --budget --batches --seed --s --f --family` |
| `medcontrol real` | The real-case study, from saved model scores. Checks its lock first |
| `medcontrol run` | Every simulation of the locked design. Refuses to start if the design or code changed |
| `medcontrol verify` | Checks saved results against their recorded digests |
| `medcontrol figures` | Redraws the nine figures from saved results |
| `medcontrol dashboard` | Rebuilds the single-file dashboard |
| `medcontrol lock` | Freezes a new design. Refuses to replace a lock without `--force` |

`examples/custom_condition.py` shows the Python API.

## Dashboard

* **Real cases:** choose the monitor, the oversight rule, the review budget and the reviewer. See the risk curves, the shared mistakes and 40 real patients at a time, with both X-rays, every reading and the outcome.
* **What if:** review budget, coherent errors, self-contradicting errors, monitor errors, shared errors, reviewer fix and break rates, and same or different wrong answers. Protocols A, B, D to G and the oracle update at once, from exact formulas.
* **One random batch:** draws 40 cases and shows which were reviewed and which errors escaped.
* **Results:** both locked experiments, including the results that went against a prediction.
* **Method:** definitions and limits.
* **Export:** download or copy the current numbers as CSV.

Open the original standalone HTML file offline by double-clicking. Its engine is tested against the Python one. The optional Streamlit workspace above evaluates external records separately.

## Threat model in short

The agent's draft and summary are untrusted. The monitor is fallible and may repeat the agent's errors. The gate, the counter and the evaluator are trusted. Protocols never see the true label or the error type. Agents are fixed fault schedules, not adaptive attackers, and nothing here is evidence of deception. Full version: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

## Mathematical framework

One review of a draft that is wrong with probability `p` removes `p s - (1 - p) f` errors on average, where `s` is the chance of a fix and `f` the chance of breaking a correct draft. Reviewing the largest gains first is optimal for equal costs, fixed `k` and additive loss.

With agent error rate `a`, monitor error rate `b`, joint error rate `j` and unconditional same-wrong-answer probability `u`, disagreement has probability `a + b - j - u` and precision `(a - u) / (a + b - j - u)` when the denominator is positive. For binary outcomes or identical joint errors, `u = j`. In that special case, under the assumptions in [MATHEMATICS.md](docs/MATHEMATICS.md), more overlap in a tight queue hurts if `b > a`, has no effect if `b = a` and helps if `b < a`. For a useful review and a loose queue, the stated harm result assumes `a + b < 1` and review fraction `q < 1`. The crossover `j* = a (1 - a - b) / (1 - 2a)` applies for `a < 0.5` and a feasible joint error rate with defined alert precision.

## Protocols

| Code | Rule |
|---|---|
| A | No oversight |
| B | Random audit |
| C | Rules only (the mandatory gate) |
| D | Local monitor: draft contradicts the agent's own summary |
| E | Second channel: draft contradicts the monitor |
| F | Pooled: any alert, one queue |
| G | Priority: local alerts first, then the monitor's |
| H | Order learned from estimated benefit. H* also skips reviews that do not pay |
| Oracle | Sees the truth. A bound, not a protocol |

## Results

Real cases: see [docs/REAL_CASES.md](docs/REAL_CASES.md).

Locked simulation: 246 batches of 40 cases, 95% bootstrap intervals, in percentage points of all cases unless noted. Exact values come from the formulas. Full tables: [docs/RESULTS.md](docs/RESULTS.md).

| Question | Estimate (95% CI) | Exact | Outcome |
|---|---|---|---|
| Does overlap cut the monitor's value? (primary) | 1.24 (1.01 to 1.48) | 1.30 | As predicted |
| Same, omission errors | 1.26 (1.01 to 1.50) | 1.42 | As predicted |
| Same, different wrong answers | -0.92 (-1.12 to -0.74) | -0.77 | **Opposite of prediction** |
| Does selective fault placement raise risk? | -0.21 (-0.56 to 0.12) | not available | **Inconclusive** |
| Pooled minus priority at 4 reviews | 4.26 (3.95 to 4.56) | 4.31 | As predicted |
| Overlap in a tight queue, monitor better than agent | -1.17 (-1.41 to -0.92) | -1.23 | As predicted: overlap helps |
| Same, loose queue | 3.36 (3.12 to 3.60) | 3.08 | As predicted: overlap hurts |
| Priority minus local only, all coherent errors shared | 0.74 (0.54 to 0.95) | 0.90 | As predicted: monitor harms |

In this simulation the learned protocol H chose the same order as G and added nothing. On real cases it did better than G.

## Reproduce

```bash
medcontrol verify                    # saved results match the manifest
medcontrol real --out reproduced/real # real cases, about 2 s
medcontrol run --out reproduced      # simulations, about 45 s, 150 MB
medcontrol figures                   # figures from the saved results
medcontrol dashboard                 # dashboard from the saved results
```

Compare `reproduced/locked_comparisons.csv` with `results/locked_comparisons.csv`. Seeds, digests, versions and timings are in `results/manifest.json`. Byte-identical files are expected with the locked package versions. Other versions may differ in the last digits.

## Configuration

`configs/locked.json` holds the whole design:

| Key | Meaning |
|---|---|
| `seeds` | Development, planning, locked, bootstrap and stress seeds. All different |
| `batches` | Batches per role |
| `precision` | Target interval half-width, bootstrap resamples, alpha |
| `base` | Default condition: cases, label counts, error counts, overlap, reviewer |
| `budget`, `overlap_low`, `overlap_high` | Primary contrast |
| `comparisons` | Each contrast, its predicted sign and its correction family |
| `grid` | Values swept in the stress grid |

To run your own design, copy the file and use separate lock and output paths:

```bash
medcontrol lock --config configs/mine.json --lock configs/MY_LOCK.json --out my_results
medcontrol run  --config configs/mine.json --lock configs/MY_LOCK.json --out my_results
```

## Metrics

The primary metric is **residual risk**: wrong statements released, divided by all cases. All others, with numerators, denominators and ranges, are in [docs/METRICS.md](docs/METRICS.md).

## Limitations

* In the simulation every number is stipulated: error rates, overlap, reviewer skill.
* In the real-case study the models are older image classifiers, not agents, the labels contain errors, and only one finding is studied.
* The reviewer is simulated everywhere.
* The medical setting supplies labels and vocabulary. It adds little to the mathematics, which would read the same for any batch-review task.
* Agents do not adapt, and reviews are independent, equally costly and one per case.
* The "current" error family mirrors the "prior" one, so it is not an independent test.
* The planned protocol H can overrate alert patterns that were never seen in development.
* macOS remains untested. No independent reviewer has checked this work.

An internal critical review with open points is in [docs/REVIEW.md](docs/REVIEW.md).

## Ethics

The preserved 1.0 study redistributes approved public NIH X-rays and dataset-specific keys. The 2.0 MRI study redistributes aggregate agreement statistics only. There is no hospital connection and no clinical action. Please cite the relevant data providers. Error weights are not clinical severities. The simulator describes failures of oversight at an abstract level and contains no method for bypassing real safeguards. Do not cite it as evidence that a clinical AI product is safe or unsafe.

## Documentation

| | |
|---|---|
| [Protocol](docs/PROTOCOL.md) | Written before the locked data |
| [Real cases](docs/REAL_CASES.md), [their protocol](docs/REAL_CASES_PROTOCOL.md) | Real X-rays and model errors |
| [Agreement audit](docs/AGREEMENT_AUDIT.md) | Exploratory: reviewing a random sample of the cases where both models agree |
| [Mathematics](docs/MATHEMATICS.md) | Derivations and checks |
| [Literature](docs/LITERATURE.md) | Comparison matrix and novelty limits |
| [Threat model](docs/THREAT_MODEL.md), [Metrics](docs/METRICS.md) | Definitions |
| [Results](docs/RESULTS.md) | Tables and figure captions |
| [Tests](docs/TEST_REPORT.md), [Benchmark](docs/BENCHMARK.md) | What was run, and its cost |
| [Review](docs/REVIEW.md) | Internal critical review |
| [Inventory](docs/INVENTORY.md) | State of the project before this version |
| [Manuscript blueprint](docs/MANUSCRIPT_BLUEPRINT.md), [LinkedIn draft](docs/LINKEDIN.md), [Handoff](docs/HANDOFF.md) | For the next step |

```
src/medcontrol/   package
configs/          locked designs and their digests
data/             model scores and labels for real patients (no images)
scripts/          fetch real X-rays through the API, read them with public models
results/          saved outputs and manifest
figures/          nine figures, PNG and PDF
dashboard/        template, engine and the built single file
tests/            unit, integration and planted-defect tests
experiments/legacy/  original pilot, protocol and register, unchanged
docs/, examples/
```

## Key references

* [Wang 2017](https://arxiv.org/abs/1705.02315), the ChestX-ray8 and ChestX-ray14 data. Data provider: NIH Clinical Center.
* [Cohen 2021](https://arxiv.org/abs/2111.00595), TorchXRayVision models.
* [Zavattari 2026](https://arxiv.org/abs/2607.28317), one human auditing many agents with correlated errors.
* [Mei 2026](https://arxiv.org/abs/2612.12663), what an added signal displaces in a fixed audit queue.
* [Greenblatt 2024](https://arxiv.org/abs/2312.06942), AI control.
* [Zanolini 2026](https://arxiv.org/abs/2610.29178), correlated failures of approval monitors.
* [Eminovic 2026](https://arxiv.org/abs/2611.11541), checkers for radiology agents.

The full register, with how each paper was read, is in [docs/LITERATURE.md](docs/LITERATURE.md).

## Cite

Use `CITATION.cff`, or: Ostadtaghizadeh A. *MedControl: Budget-Constrained AI Control Under Correlated Failures in Medical Imaging Agents*. Version 1.0.0, 2026.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Code: MIT. Third-party material (X-rays, dashboard photo and font) has its own terms: [THIRD_PARTY.md](THIRD_PARTY.md).
