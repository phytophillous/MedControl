# Research roadmap and open work

## Follow-up milestones for the 2.0 preview

Baseline fcd995c. These milestones refine the original four phases. A checked item requires a linked test or report. The numbers in parentheses refer to the original development brief. All work remains research-only.

### M1 — Multi-site evaluation on synthetic data (1–5, 10, 12, 17)

Implemented in medcontrol.federated. See [multi-site evaluation](FEDERATED_EVALUATION.md) and tests/test_federated.py.

- [x] Define a versioned round, site and cohort contract including model versions, class mapping and missing-label policy. Reject mixed contracts and duplicate submissions.
- [x] Run three simulated sites with unequal sizes. Reconcile counts, joint errors, overlap, phi and conditional errors against one pooled SDK evaluation, including missing and constant outcomes.
- [x] Test malformed and absent submissions. Report included and excluded counts and exchanged bytes. Keep raw records local. State the disjoint-patient assumption.

### M2 — Data protection and secure aggregation (7, 10, 13, 17)

Local data protection and an optional BFV encrypted-sum prototype are implemented. See [M2 guide](SECURE_AGGREGATION.md).

- [x] Define the adversary, minimum participation, dropout and collusion assumptions. Implement minimization, access checks, retention controls and redacted audit events.
- [x] Evaluate Flower and test a multi-process encrypted round with TenSEAL. Check missing sites, duplicate rejection, dropout and parity with M1. Document coordinator visibility.
- [ ] Verify independent security audit coverage for the chosen backend and protocol, and validate authenticated deployment with independent key custody before sensitive data use.

### M3 — Privacy accounting (10, 16, 17)

- [x] Keep seeded noise_trial as a utility demo. Define adjacency, patient contribution bounds, epsilon, delta and composition for released statistics.
- [x] Test budget exhaustion and repeated releases. Report distortion across sample sizes. Evaluate Opacus separately for model training if applicable.
- [ ] Independently validate the release implementation and contribution enforcement across actual institutions before deployment. See [M3 guide](DIFFERENTIAL_PRIVACY.md).

### M4 — Integrity and communication (10, 11, 17)

- [x] Extend local signature and key establishment trials to signed round manifests, trusted key rotation, tamper and replay rejection and authenticated HPKE messages in a separate-process synthetic exchange.
- [x] Repeat classical and post-quantum benchmarks. Report timing distributions, memory scope, key and payload sizes and communication cost separately.
- [ ] Independently review the protocol and key custody, and validate authenticated remote deployment before sensitive data use. See [M4 guide](POST_QUANTUM_SECURITY.md).

### M5 — Oversight and robustness (5–8, 12, 15, 16)

The [M1–M4 integration audit](M1_M4_AUDIT.md) is complete for the synthetic research preview. The audit retains the outstanding external security and validation items above and records one open Pillow dependency advisory.

- [x] Compare the current four-cell ranking and greedy allocation against fitted policies and cost-aware optimization. Lock independent development and test splits. Test leakage, capacity, reviewer heterogeneity and sensitivity to budgets.
- [x] Evaluate paired intervals, ablations, false alarms and detection delays under known synthetic shifts. Separate observed changes from causal explanations.
- [ ] Validate external hospital, device and temporal shifts with appropriately licensed, patient-separated cohorts and independent reference labels. See [M5 results](M5_RESULTS.md).

### M6 — Imaging and structured outputs (4, 9, 16)

- [x] Exercise actual optional PyTorch and MONAI outputs against known masks. Document spatial alignment and task-specific detection and structured language evaluation.
- [x] Evaluate linked public brain MRI AI and QA masks, record provenance and patient-level support, and exercise synthetic CTA/MRA geometry and detection. See [M6 imaging results](M6_IMAGING_RESULTS.md).
- [ ] Evaluate licensed external CTA/MRA predictions on an appropriate independent cohort, independent MRI reference labels and actual structured vision-language output panels. Keep histopathology as a later extension.

### M7 — Research workspaces and API (7, 12–15, 17)

- [x] Connect approved multi-site summaries and benchmarks to the SDK and dashboard. Test isolated roles, feedback history, export and retention across sessions.
- [x] Test API limits, errors and authorization. Exercise all three workspaces in a browser and verify the original standalone dashboard separately.
- [ ] Remote production authentication, durable storage and independent privacy/security review remain release and deployment work. See [M7 research workspaces](M7_WORKSPACE.md).

### M8 — Study evidence and release review (1–3, 15–22)

- [x] Maintain separate protocol links and [evidence records](RESEARCH_EVIDENCE.md) for the four studies below. Distinguish synthetic tests, external cohorts and independent review. Document unavailable evidence and avoid unsubstantiated novelty claims.
- [x] Complete local scientific and technical release review, document rights and dependency findings, and prepare the research release candidate. See [release review](RELEASE_REVIEW.md).
- [x] Verify image usage terms and provenance, and assess application exposure to the Pillow advisory. See the [follow-up release review](RELEASE_REVIEW.md).
- [ ] Complete hosted cross-platform CI and upgrade Pillow when an official patched release is available.

At each milestone run targeted tests, the complete available suite and medcontrol verify. Compare protected assets to v1.0.0, update DEVELOPMENT.md with results and limitations, and commit reviewable changes separately.

## Research questions

1. Replicate shared errors using independently adjudicated references and independent versus related model families. Trace literature before making novelty claims.
2. Preregister matched oversight experiments, ablations, multiple reviewer skill profiles and variable costs. Compare conditional joint-error rankings with learned policies. Extend simultaneous benchmark panels and quantify interval coverage.
3. Validate temporal and site shift on licensed, patient-separated MRI and vascular cohorts. Verify PyTorch and MONAI runtime adapters. Add independently adjudicated structured language tasks, then histopathology.
4. Evaluate authenticated multi-site transport, secure sums and dropout behavior using an audited provider. Compare utility and communication under documented privacy accounting. Review key management and conduct repeated resource measurements.

Before stable publication, review the outstanding dependency item in the release review and run CI across platforms. Research preview only.
