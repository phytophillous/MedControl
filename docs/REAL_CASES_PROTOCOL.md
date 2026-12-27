# Protocol for the real-case study

Written before any model read a test patient. Frozen in `configs/REAL_LOCK.json`.

## Question

When agent, second look and monitor are real models that read real chest exams, does the monitor add value under a fixed review budget, and does it add less when it learned from the same images as the agent?

## Cases

NIH ChestX-ray14: frontal chest X-rays, public and de-identified. The finding is pleural effusion. A case is one patient with two consecutive exams, which gives a change label: absent, new, resolved or persistent. One pair is drawn at random per patient, so patients are independent. Side is not recorded in this dataset, so it is dropped here.

* **Development:** 600 patients from the first two files of the official training split. Used for thresholds and for the learned order (protocol H).
* **Test:** every patient of the official test split with at least two exams (1,424 patients).

## Readers

Public TorchXRayVision DenseNet-121 models, used as they are. No training. None of the four learned from NIH images.

| Role | Weights | Learned from |
|---|---|---|
| Agent | `mimic_ch` | MIMIC-CXR (Boston) |
| Second look | Same model on the mirrored image | Same |
| Monitor, same images | `mimic_nb` | The same MIMIC-CXR images, labeled by another tool |
| Monitor, other US hospital | `chex` | CheXpert (Stanford) |
| Monitor, other country | `pc` | PadChest (Alicante) |

Each model calls effusion at the threshold where its call rate on development patients equals the label rate there. Reviewer: simulated, expected value, fix rate 0.9, break rate 0.02.

## Comparisons

Outcome: expected wrong releases as a share of all cases. Budget: 20% of cases, the same as 8 of 40. Tight budget: 5%.

* **R1, primary.** Gain of the priority rule over local-only with the PadChest monitor, minus the same gain with the same-images monitor. Predicted above zero.
* **R2.** Local-only minus priority, for each monitor. Predicted above zero.
* **R3.** Pooled minus priority at the tight budget, for each monitor. Predicted above zero, as in the simulation.
* **R4.** Priority minus learned order, for each monitor. Predicted above zero.
* **R5.** Random audit minus second channel alone, for each monitor. Predicted above zero.

Intervals: 95% percentile bootstrap over patients, 5,000 resamples, with thresholds and learned order held fixed. R2 to R5 are Holm-corrected together. All are reported whatever their direction.

**Added check.** The primary contrast of protocol 1.0 with scripted errors placed on real label pairs.

## Known weaknesses

* **The reference is not the truth.** Labels were mined from reports by software. The dataset authors expect accuracy above 90%. A wrong label makes agent and monitor look wrong together, so measured overlap is partly label error. We report the label error rate that would explain all of it.
* Unlike in the simulation, error rates differ between monitors, so R1 mixes overlap with quality.
* These are older image classifiers, not agents. Their errors are ordinary mistakes.
