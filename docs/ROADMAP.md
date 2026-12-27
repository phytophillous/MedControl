# Research roadmap and open work

## Follow-up milestones for the 2.0 preview

Baseline fcd995c. These milestones refine the original four phases. A checked item requires a linked test or report. The numbers in parentheses refer to the original development brief. All work remains research-only.

### M1 — Multi-site evaluation on synthetic data (1–5, 10, 12, 17)

Current privacy.local produces a paired error table. aggregate pools plaintext tables and cannot identify repeated submissions.

- [ ] Define a versioned round, site and cohort contract including model versions, class mapping and missing-label policy. Reject mixed contracts and duplicate submissions.
- [ ] Run three simulated sites with unequal sizes. Reconcile counts, joint errors, overlap, phi and conditional errors against one pooled SDK evaluation, including missing and constant outcomes.
- [ ] Test malformed and absent submissions. Report included and excluded counts and exchanged bytes. Keep raw records local. State the disjoint-patient assumption.

### M2 — Data protection and secure aggregation (7, 10, 13, 17)

SecureSum is an interface. The local API has two roles and in-memory storage.

- [ ] Define the adversary, minimum participation, dropout and collusion assumptions. Implement minimization, access checks, retention controls and redacted audit events.
- [ ] Evaluate Flower and an audited secure sum backend. Test a multi-process synthetic round, failure below quorum, duplicate rejection and parity with M1. Document what the coordinator can observe.

### M3 — Privacy accounting (10, 16, 17)

- [ ] Keep seeded noise_trial as a utility demo. Define adjacency, patient contribution bounds, epsilon, delta and composition for released statistics.
- [ ] Test budget exhaustion and repeated releases. Report distortion across sample sizes. Evaluate Opacus separately for model training if applicable.

### M4 — Integrity and communication (10, 11, 17)

- [ ] Extend current local signature and key establishment trials to signed round manifests, trusted key rotation, tamper and replay rejection and authenticated transport via maintained libraries.
- [ ] Repeat classical and post-quantum benchmarks. Report timing distributions, memory scope, key and payload sizes and communication cost separately.

### M5 — Oversight and robustness (5–8, 12, 15, 16)

- [ ] Compare the current four-cell ranking and greedy allocation against fitted policies and cost-aware optimization. Lock independent development and test splits. Test leakage, capacity, reviewer heterogeneity and sensitivity to budgets.
- [ ] Evaluate paired intervals, ablations, false alarms and detection delays under known shifts. Separate observed changes from causal explanations.

### M6 — Imaging and structured outputs (4, 9, 16)

- [ ] Exercise actual optional PyTorch and MONAI outputs against known masks. Document spatial alignment and task-specific detection and structured language evaluation.
- [ ] Begin with licensed brain MRI, then CTA/MRA. Record provenance, patient splits and external validation limits. Keep histopathology as a later extension.

### M7 — Research workspaces and API (7, 12–15, 17)

- [ ] Connect approved multi-site summaries and benchmarks to the SDK and dashboard. Test isolated roles, feedback history, export and retention across sessions.
- [ ] Test API limits, errors and authorization. Exercise all three workspaces in a browser and verify the original standalone dashboard separately.

### M8 — Study evidence and release review (1–3, 15–22)

- [ ] Maintain separate protocols and evidence records for the four studies below. Distinguish synthetic tests, external cohorts and independent review. Document unavailable evidence and avoid novelty claims without literature review.
- [ ] Check third-party rights, dependency scans, platform CI, clean package installation and reproducibility. Record release blockers and keep publication separate.

At each milestone run targeted tests, the complete available suite and medcontrol verify. Compare protected assets to v1.0.0, update DEVELOPMENT.md with results and limitations, and commit reviewable changes separately.

## Research questions

1. Replicate shared errors using independently adjudicated references and independent versus related model families. Trace literature before making novelty claims.
2. Preregister matched oversight experiments, ablations, multiple reviewer skill profiles and variable costs. Compare conditional joint-error rankings with learned policies. Extend simultaneous benchmark panels and quantify interval coverage.
3. Validate temporal and site shift on licensed, patient-separated MRI and vascular cohorts. Verify PyTorch and MONAI runtime adapters. Add independently adjudicated structured language tasks, then histopathology.
4. Evaluate authenticated multi-site transport, secure sums and dropout behavior using an audited provider. Compare utility and communication under documented privacy accounting. Review key management and conduct repeated resource measurements.

Before public release, resolve dashboard photo rights, independently review derivations and permissions, run CI across platforms and inspect dependency findings. Research preview only.
