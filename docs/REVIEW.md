# Internal critical review

Written by the same AI assistant that built the toolbox, taking six viewpoints in turn. **No independent person took part.** It does not replace external review.

## Critical

| # | View | Issue | Status |
|---|---|---|---|
| C1 | AI safety | The original pilot changed the monitor's error rate together with overlap | Fixed. A test now fails if the margins drift |
| C2 | AI safety | Close prior work was missing: fixed audit budgets with correlated errors at matched margins, and displacement in audit queues | Added. Novelty claims withdrawn |
| C3 | All | Every quantity was stipulated, so nothing was known about real overlap | Partly fixed. Overlap is now measured for four public image models on 1,424 patients. **Open** for modern agents |
| C4 | Medical imaging | The real-case reference is a report-mined label. Wrong labels create overlap by themselves | **Open.** Needs radiologist-confirmed labels. The needed error rate is reported |

## Major

| # | View | Issue | Status |
|---|---|---|---|
| M1 | Statistics | The primary contrast can be computed exactly, so its p-value tests only the code | Disclosed. Exact values shown beside each estimate |
| M2 | Statistics | The local-only arm cancels from the primary contrast | Disclosed |
| M3 | Statistics | X5 duplicates X3, and "current" mirrors "prior" | Disclosed. Neither counts as extra support |
| M4 | Statistics | S1 was underpowered. The stress grid puts its effect near 0.08 points, below what 246 batches can resolve | Reported as inconclusive |
| M5 | Human factors | Reviewers do not tire, learn, anchor on the draft or differ in time per case | **Open** |
| M9 | AI safety | The simulation assumes the first alert is always right. On real cases it was right 60% of the time, and the predicted harm from pooling did not appear | Reported in the README as a main result |
| M10 | Statistics | The real primary contrast mixes overlap with monitor quality | Disclosed. Not separable with three monitors |
| M11 | Engineering | Rows of the real tables are not in random order, against the locked script text | Disclosed. Test results use all patients |
| M6 | Radiology | One binary finding, no images, no uncertainty, equal error costs | **Open.** Stated in the README |
| M7 | AI safety | No adaptive attacker. "Strategic stress" is a fixed schedule | **Open.** Labeled |
| M8 | Medical imaging | The clinical setting is not needed for the mathematics | Disclosed |

## Minor

| # | View | Issue | Status |
|---|---|---|---|
| m1 | Engineering | Add-one smoothing gives an unseen alert pattern a 50% error estimate | Kept as pre-specified, disclosed |
| m2 | Engineering | Not run on Windows or macOS | **Open.** A workflow file is included and has not been run |
| m3 | Statistics | Stress-grid cells share random draws and are not independent | Disclosed |
| m4 | Editor | Many papers were read through automatic summaries | Marked in the register |
| m5 | Editor | The dashboard photo's license was not checked | Flagged in `THIRD_PARTY.md` |

## Optional

Unequal review costs, several findings per exam, sequential budgets across batches, and monitors with graded scores.

## Verdict

Sound as a teaching tool and benchmark. Not sufficient as evidence about real medical AI. A paper would need C4, a modern agent and a complete citation trace first.
