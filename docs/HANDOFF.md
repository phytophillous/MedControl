# Handoff

For a person or agent who continues this work.

**State.** Version 1.0.0 is complete: a simulator, and a study of real model errors on real X-rays. Nothing has been published.

**Do not change** `configs/locked.json`, `configs/LOCK.json`, `results/`, `experiments/legacy/`, the files named in `configs/REAL_LOCK.json` or the scientific modules named in `configs/LOCK.json`. `medcontrol run` and one test fail if you do. For a new design, make a new config, new seeds and a new lock beside the old ones.

**Start here.** README, then `docs/MATHEMATICS.md`, then `docs/REVIEW.md` for open points. Run `pytest` and `medcontrol verify` before touching anything.

| Module | Role |
|---|---|
| `scenarios`, `agents`, `evidence`, `reviewers` | Generate one paired world |
| `oversight` | Protocols as priority tables |
| `simulation`, `metrics` | Run and count |
| `theory` | Exact expectations |
| `safety_gate` | Case-by-case workflow, independent of the fast engine |
| `experiments`, `statistics`, `cli` | Locked run |
| `realcases` | Real X-ray study, from saved model scores |
| `visualization`, `dashboard` | Output |

**Facts that are easy to get wrong**

* The local-only arm cancels from the primary contrast.
* "current" mirrors "prior". X5 equals X3.
* Shared errors help in a tight queue when the monitor is better than the agent.
* Correlation as such is not the harm. Agreement on the same wrong answer is.

**Next steps, in order of value**

1. Repeat the real-case study with radiologist-confirmed labels. Google offers adjudicated labels for part of NIH ChestX-ray14 through a request form.
2. Repeat it with a modern agent. This needs approval for any model cost.
3. Trace citations of the six closest papers in `docs/LITERATURE.md`.
4. Independent review of derivations and code.
5. Run the tests on Windows.

**Needs the owner's decision:** publishing, any paid or GPU work, any change to the research question, and the photo license.
