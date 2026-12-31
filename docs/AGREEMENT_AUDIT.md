# Exploratory: auditing the cases where both models agree

**Exploratory, not pre-specified.** This was added on 2026-12-31, after the locked [real-case study](REAL_CASES.md) and after its test results were known. It changes no locked file and is not part of the study's planned comparisons.

## Question

If limited human review goes to the cases where two models disagree, nobody looks at the cases where both make the same mistake. How much review capacity must go to a random sample of agreements to estimate what both models miss, and what does that cost?

The question was raised by a reader in a public discussion of the study.

## Setup

* The 1,424 test patients of the real-case study, with 20% review capacity (284.8 expected reviews).
* `n` reviews go to a simple random sample of the cases where the agent's draft equals the monitor's reading. The rest follow the learned order, which at this capacity reviews only disagreements.
* The reviewer is simulated as in the study: corrects a wrong result with probability 0.9 and spoils a correct one with probability 0.02.
* "Wrong" means different from the label mined from the radiology report.

## Results

Monitor trained in another country (PadChest). The models agree on 981 patients, and 167 of those agreements are wrong: a hidden error rate of 17.0%.

| Reviews moved to agreements | Share of capacity | 95% margin on the hidden error rate | Wrong releases, all cases |
|---|---|---|---|
| 0 | 0% | no estimate | 20.8% |
| 28 | 10% | ±13.7 points | 21.7% |
| 57 | 20% | ±9.5 points | 22.7% |
| 100 | 35% | ±7.0 points | 24.1% |
| 142 | 50% | ±5.7 points | 25.7% |

A fifth of the capacity shows that there is a real problem, but not its exact size. It also raises wrong releases by 1.9 points, because an audited agreement is less often wrong than the disagreement it replaces.

The other two monitors show the same pattern. With a fifth of the capacity:

| Monitor learned from | Hidden error rate | 95% margin | Wrong releases without audit | With audit |
|---|---|---|---|---|
| The agent's own images | 24.0% | ±10.8 points | 21.3% | 22.9% |
| Another US hospital | 21.7% | ±10.4 points | 21.1% | 22.6% |
| Another country | 17.0% | ±9.5 points | 20.8% | 22.7% |

All values: [agreement_audit.csv](../results/exploratory/agreement_audit.csv).

## Limits

* The margin is the normal 95% half-width for a sample without replacement, computed at the true rate. It assumes the audit reveals whether each sampled case is wrong. A real reviewer would miss some errors and raise some false ones, which biases the estimate unless corrected.
* It covers sampling of the audit only, not uncertainty from having these particular patients. No interval is given for the cost.
* Report-mined labels contain errors, and a wrong label makes both models look wrong together. The hidden error rate may therefore be overstated.
* The benefit of the audit is not counted. Knowing the hidden error rate could change later decisions, which this one-batch calculation does not model.
* Audits could be pooled over several batches for a tighter estimate if the hidden error rate is stable. That was not tested.
* One finding, older image classifiers and a simulated reviewer. This is not advice on clinical review policy.

## Reproduce

```bash
python scripts/agreement_audit.py    # offline, a few seconds
```
