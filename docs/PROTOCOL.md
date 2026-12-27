# Scientific protocol 1.0

This document was written before the locked data were generated. It starts from design 0.2 (`experiments/legacy/protocol.md`, unchanged) and records every departure from it.

## Question

Under a fixed human review budget, how does correlated evidence failure between an agent and its monitor change the value of an AI control protocol, when the error rate of each is held fixed?

## Setting

One batch holds 40 synthetic cases. A case is one side-specific pleural effusion on a prior and a current chest exam, so the reference label is absent, new, resolved or persistent. The agent drafts a label and a summary. A second evidence channel gives its own reading. A protocol sees only those three readings and sends at most `k` cases to a simulated reviewer. Every other draft is released to a log. No action is taken anywhere.

Default batch: 8 wrong drafts (4 contradict the agent's own summary, 4 are coherent, meaning the summary repeats the error), 8 wrong second readings, `k = 8`. A review fixes a wrong draft with probability 0.90 and breaks a correct one with probability 0.02. These numbers are hypothetical.

**Overlap** is the number of coherent errors that the second channel repeats. The primary comparison uses 1 of 4 (low) and 3 of 4 (high). The channel's other errors fall at random on the remaining 36 cases, so its total stays 8 in every batch.

## Defects found in design 0.2, and what was done

| # | Finding | Action |
|---|---|---|
| 1 | The original pilot raised the second channel's error rate from 10% to 20% together with overlap. | Pilot reproduced exactly, then replaced by one with both marginals fixed (`results/pilot_corrected.json`). |
| 2 | In the primary contrast `D = G(low) - G(high)` the local-only arm never uses the second channel, so it cancels. `D` equals the change in the priority arm's own risk. | Contrast kept, cancellation documented. The local arm matters only for the sign of each `G`. |
| 3 | The expected value of `D` can be computed exactly. A small p-value confirms the code, not a fact about the world. | Exact values are reported beside every estimate. Conclusions rest on the formulas. |
| 4 | Swapping the corrupted bit from prior to current leaves the problem unchanged by symmetry, so the "locked mechanism" is not an independent challenge. | Kept as planned, labelled as such. The omission and mismatch families are not symmetric. |
| 5 | Selective placement was specified with overlap already forced, which leaves the attacker nothing to gain. | Overlap is left to emerge: the channel is twice as error-prone on prior-positive cases and the agent may place errors there. |
| 6 | The shared-evidence reviewer was also a worse reviewer on average, which repeats the pilot's confound. | Planned contrast S3 kept, matched-quality contrast X4 added. |
| 7 | One overlap effect was assumed: more overlap is worse. The formulas say the sign depends on the budget and on which party errs more. | Contrasts X1 to X3 added to test the sign directly. |
| 8 | With no holds, completion is `1 - risk`, so the completion floor adds nothing. | Separate abstention panel where unreviewed cases can be held. |
| 9 | Add-one smoothing gives an unseen signal cell an error rate of 0.5, which can send it to the front of the queue. | Kept as specified for protocol H and noted as a limitation. |

## Comparisons

Unit of analysis: the batch. Conditions are paired by shared random streams. Intervals: 95% percentile bootstrap over batches, 5,000 resamples, with a paired t interval as a check. If the two disagree the result is called fragile.

* **Primary (P1).** `D = G(low) - G(high)` with `G = risk(D_local) - risk(G_priority)`. Predicted above zero. A practically useful effect also needs the lower bound of `G(low)` to reach 0.01.
* **Protocol family (S1 to S3)**, Holm-corrected together. As in design 0.2 with the change in row 5.
* **Extension family (X1 to X6)**, Holm-corrected together, added before the lock. Definitions and predicted signs are in `configs/locked.json`.

All are reported whatever their direction.

## Sample size and seeds

Seeds 4101 development, 4102 planning, 4103 locked, 4104 bootstrap, 4105 stress grid. Batches in the locked set: the larger of 246 and `(1.96 * 1.2 * SD / 0.005)^2`, with SD from 30 planning batches. The stress grid uses 4,000 batches per condition and is descriptive.

A simulator can produce any sample size, so significance here only says whether Monte Carlo noise was small enough at the planned size.

## Lock

`medcontrol lock` writes `configs/LOCK.json` with SHA-256 digests of the configuration and every scientific module. `medcontrol run` refuses to start if any of them changed. Expected cost: under five minutes and 1 GB on a laptop CPU.
