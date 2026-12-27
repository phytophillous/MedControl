# MedControl 1.0 audit and migration record

The local annotated tag v1.0.0 records df74ea1. Its 337 tracked files have the same Git tree (10242732191eb7e3dd0e024fe71609879b43bd26) as the supplied archive's original checkout. This is a local recovery point. Remote tag protection is unset.

## Research and software inventory

| Layer | Entry points and dependencies |
|---|---|
| Package | Python >=3.11, NumPy, SciPy, pandas, matplotlib. Top level exposes __version__. Torch and imaging tools belong to the optional real extra. |
| Synthetic | scenarios.Condition, stream and draw_truth define prior/current bits and independent seeded streams. agents.draw_agent creates local or inherited faults. evidence.PublicView exposes drafts and readings. reviewers.draw_reviewer couples hypothetical corrections and induced errors across policies. |
| Allocation | oversight.cell_index, select and fit_benefit_table use two signals and shared tie breaks. A none, B random, C mandatory rules only, D local, E second, F pooled, G priority, H development gain, H* capped gain. Shuffling is a control and oracle is evaluator-only. safety_gate.Workflow and replay enforce transitions separately. |
| Runs | simulation.generate, choose, evaluate and run feed metrics.count_events and summarize. Release and hold rules affect completion. theory.exact_errors enumerates supported overlap distributions. Weighted emergent placement requires simulation. |
| Inference | experiments.calibrate, lock, verify_lock, run_locked, run_grid, corrected_pilot and run_gate. statistics provides paired tests, whole-batch bootstraps and Holm correction. 246 locked batches. The original pilot confounded margins with overlap. |
| Public scores | realcases.load, thresholds, readings, analyse, controlled, verify_real and run_real. Four model score streams plus mirrored agent. Development prevalence sets thresholds. Prior/current effusion changes yield four categories. Test CSV has 1,424 distinct patient keys. |
| Outputs | cli.main dispatches lock, run, verify, simulate, real, figures and dashboard. visualization.make_all and dashboard.build use saved results. The standalone HTML embeds a JS exact engine. CLI simulate exposes a subset of policies. CSV is an output format and realcases expects a specific wide schema. |

## Constraints and sequence

Keep configs, data, scripts/fetch_real_cases.py, docs/REAL_CASES_PROTOCOL.md, experiments/legacy, results, figures, original dashboard, tests and locked Python modules unchanged. Use separate seeds, configs and output directories for new studies. Reuse evidence.dependence and simulation.run. Avoid shadowing oversight.py with a directory.

1. Add core schemas and adapters, then reliability, evaluation and sdk. Update package exports, metadata, examples, tests and guides.
2. Add review allocation, feedback and robustness with a separate development split. Never use test truth for allocation.
3. Isolate imaging integrations, privacy and optional cryptographic experiments.
4. Add optional services, UI and benchmark submissions. Check third-party assets before any public release.

Current limits include report-mined references, hypothetical human performance, one finding, unequal monitor quality, mirrored scenarios and redundant contrasts. See REVIEW.md for inconclusive and adverse results. No independent clinical validation. The background photo provenance remains unresolved. CI is configured for Windows and Linux but local results do not establish remote CI status.

## Baseline execution

Windows, Python 3.11.4, NumPy 2.4.6, pandas 3.1.2, SciPy 1.17.1, pytest 9.2.0 and Node 26.15.1. Ran from source before SDK edits. All 211 tests passed in 11.57 s including the JS comparison. Both locks and six manifest outputs verified. Development and test had 600 and 1,424 distinct patients with zero shared keys. Tests regenerate locked comparisons and real tables. No models were retrained or images downloaded. This was a structural inventory and targeted review, not independent validation of every derivation or citation.

[Original signatures and import graph](V1_API.md)
