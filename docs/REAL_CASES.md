# Real-case study

Real chest X-rays, real model errors, simulated reviewer. The plan was frozen before any model read a test patient: [REAL_CASES_PROTOCOL.md](REAL_CASES_PROTOCOL.md).

![Shared mistakes and risk](../figures/figure9_real_cases.png)

## Main results (1,424 test patients)

**1. Models with more similar training shared more mistakes.** The agent was wrong on 34.1% of patients.

| Monitor learned from | Monitor wrong | Both wrong | If independent | Shared mistakes with the same wrong answer |
|---|---|---|---|---|
| The agent's own images | 32.7% | 26.6% | 11.1% | 71% |
| Another US hospital | 32.2% | 24.7% | 11.0% | 66% |
| Another country | 29.6% | 20.8% | 10.1% | 56% |

**2. The monitor from another country added more, but only slightly.** Its gain was 0.32 points larger (95% interval 0.07 to 0.66). This was the primary comparison. It mixes overlap with quality, because that monitor also makes fewer errors.

**3. Our hand-written priority rule was not the best.** At 20% review, wrong releases were:

| Rule | Same images | Other US hospital | Other country |
|---|---|---|---|
| No review | 34.1% | 34.1% | 34.1% |
| Random audit | 28.2% | 28.2% | 28.2% |
| Second look only | 23.5% | 23.5% | 23.5% |
| Pooled alerts | 23.0% | 23.3% | 22.8% |
| Second look first (priority) | 23.2% | 22.9% | 22.9% |
| Monitor alone | 21.3% | 21.5% | 21.3% |
| Learned order | 21.3% | 21.1% | 20.8% |
| Oracle | 16.1% | 16.1% | 16.1% |

The learned order beat the priority rule by 1.8 to 2.0 points. Development patients showed that the monitor's alerts are worth more than the second look's, so it reviewed them first.

**4. The harm seen in the simulation did not appear here.** Pooling the monitor's alerts never raised risk at the budgets tested (0% to 40%). In the simulation a second-look alert is always right. Here it was right 60% of the time, so little was lost when other alerts took its place.

## All planned comparisons

Points of all cases. Intervals resample patients. Every Holm-adjusted p in the secondary family is 0.005, the smallest that 5,000 resamples allow.

| ID | Comparison | Same images | Other US hospital | Other country |
|---|---|---|---|---|
| R2 | Second look only minus priority | 0.30 (0.08 to 0.57) | 0.56 (0.15 to 1.01) | 0.62 (0.17 to 1.14) |
| R3 | Pooled minus priority, 5% review | 0.71 (0.40 to 1.01) | 0.86 (0.59 to 1.11) | 0.66 (0.42 to 0.91) |
| R4 | Priority minus learned order | 1.89 (0.88 to 2.93) | 1.82 (0.97 to 2.74) | 2.03 (1.29 to 2.91) |
| R5 | Random audit minus monitor alone | 6.85 (5.97 to 7.65) | 6.72 (5.95 to 7.48) | 6.94 (6.30 to 7.62) |

All signs were as predicted.

**Added check.** Scripted errors placed on real label pairs gave a primary contrast of 1.45 points (1.23 to 1.68), against 1.24 (1.01 to 1.48) on synthetic labels and 1.30 exactly.

## Read this before using the numbers

* **Reference-label uncertainty.** Software took labels from radiology reports. The frozen sensitivity calculation asks how many pairs would need to be mislabeled, with both models truly correct, to account for all excess joint error. The required fractions are 25.9%, 23.5% and 18.7%. However, only 269, 231 and 167 of 1,424 pairs have identical wrong predictions (18.9%, 16.2% and 11.7%). Thus this particular hypothetical mechanism cannot account for all excess joint error. Other label-error mechanisms and dependence remain unidentified; neither true error independence nor training causation can be established. The original calculation and results are preserved. The same-wrong column above is conditional on both models being wrong; the SDK also reports unconditional quantities.
* **Performance fell from development to test.** The agent's error rate went from 17.5% to 34.1%. The official test split holds more effusion (14.4% of images against 8.1%), and thresholds were fixed on development patients.
* **These are older image classifiers, not agents.** AUC for effusion on test images was 0.73 to 0.81. Their mistakes are ordinary, not strategic.
* **The second look is a mirrored image**, a simple stand-in for an agent's self-check.
* **One finding, no side, one pair per patient.** Labels: 1,103 absent, 128 new, 103 resolved, 90 persistent.

## Departures from the plan

* Rows in `data/real_*.csv` are not in random patient order, although the locked script says so. Patients with many exams come first. All eligible test patients were used, so test results do not depend on order. The 600 development patients therefore lean toward patients with many exams. Dashboard pictures use a separate random sample of 120.

## Data and models

| Item | Source | Terms |
|---|---|---|
| X-rays and labels | NIH ChestX-ray14. Data provider: NIH Clinical Center. [Wang 2017](https://arxiv.org/abs/1705.02315). [NIH download site](https://nihcc.app.box.com/v/ChestXray-NIHCC) | "There are no restrictions on the use of the NIH chest x-ray images", with link, citation and acknowledgment, per the [Google Cloud dataset page](https://docs.cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest) |
| API | [Hugging Face mirror](https://huggingface.co/datasets/timm/nih-chest-xray-14), fixed revision, no account needed | Points to the NIH terms |
| Models | [TorchXRayVision](https://github.com/mlmed/torchxrayvision), [Cohen 2021](https://arxiv.org/abs/2111.00595) | Apache 2.0 |

The two papers were not read in full.

## Reproduce

```bash
medcontrol real                                      # from the saved model scores, about 2 s, offline
pip install -e ".[real]"
python scripts/fetch_real_cases.py --split test      # fetch the X-rays and read them again
```

The fetch reads about 5 GB for the test split and took about 9 minutes on 4 CPU cores. Only 224-pixel copies are kept. It overwrites `data/real_test.csv`, so work on a copy.
