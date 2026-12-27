# Manuscript blueprint

**Working title.** When does a second monitor help? Error overlap and review budgets in AI oversight

**Type.** Short methods or benchmark paper, or a workshop paper. Not a clinical paper.

**One-sentence claim.** At fixed error rates and a fixed review budget, whether shared errors make a monitor less useful depends on how scarce reviews are, which system errs more, and whether the shared wrong answers match.

**Abstract skeleton.** Problem: few reviews, correlated errors. Method: exact expectations and a locked simulation at matched error rates. Result: a sign rule, a harm threshold and a reversal when wrong answers differ. Real check: four public models on 1,424 patients. Limit: report-mined labels, simulated reviewer.

| Section | Content | Source |
|---|---|---|
| Introduction | Oversight budgets, why adding a monitor displaces checks | LITERATURE |
| Related work | Zavattari, Mei, Zanolini, Jha, Greenblatt first | LITERATURE |
| Model | Two alerts, one queue, one reviewer | MATHEMATICS 1 to 2 |
| Theory | Tight and loose queue, threshold, priority against pooling | MATHEMATICS 3 to 5 |
| Experiments | Locked contrasts, including the reversal and the inconclusive one | RESULTS |
| Real cases | Shared mistakes by training source, learned order, no harm from pooling | REAL_CASES |
| Discussion | What to measure in a real system: `a`, `b`, `j`, alert volume | |
| Limitations | Copy from README, do not soften | README |

**Figures.** Main text 9, 7, 2. Supplement 1, 3, 4, 5, 6, 8.

**Do not write.** "First", "novel framework", "safe", "clinically validated", "deceptive agent".

**Needed before submission**

1. Citation tracing on the six closest papers, and full readings of the marked entries.
2. Radiologist-confirmed labels for the real cases, and at least one modern agent.
3. An independent check of the derivations and code.
4. A decision on whether the medical framing stays, given that the result is general.
