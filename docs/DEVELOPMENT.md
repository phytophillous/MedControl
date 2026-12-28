# Development checks

## First public release and hosted CI

Version 2.0.0 was published on GitHub with verified wheel, source distribution, source archive and SHA-256 checksums. The reviewed implementation retained the 349 passing local regression tests; final version and package smoke checks passed. The first hosted workflow identified a test collection error when using the pytest console entry point on Ubuntu and an outdated runner setuptools installation. Both imaging jobs passed. The optional functional tests passed before the dependency audit reported the known Pillow advisory and runner setuptools findings. The main branch workflow now invokes `python -m pytest`, keeps independent matrix jobs running, and installs setuptools 84.2.1 before auditing the optional environment. The released tag and its assets remain immutable. The Pillow advisory is still reported by CI.

## RC2 — Image rights and Pillow follow-up

Windows Python 3.11.4, full optional environment. All 349 tests passed in 123.72 seconds with the existing Starlette TestClient deprecation warning. Original two locks and six outputs matched, all 24 retrospective evidence digests verified, and pip check succeeded. The fresh scan of 62 pinned dependencies retained the one Pillow advisory with no fixed version listed and no skipped dependencies. Image provenance and the exposure assessment are in [release review](RELEASE_REVIEW.md). The original research and dashboard assets were preserved.

## M8A and M8B — Research release candidate

Windows Python 3.11.4, full optional environment. 349 tests passed in 101.25 seconds with the existing Starlette TestClient deprecation warning. Original two locks and all six outputs verified; M5 separate lock and M6 result-lock test passed. `pip check` succeeded. The independent AI review reproduced saved real-case results and identified two scientific interpretation caveats and an order-sensitive review-history bug; the documentation and queue identity were corrected. The release evidence manifest adds retrospective output digests without changing study locks. The fresh dependency scan retains the one known Pillow advisory. See [release review](RELEASE_REVIEW.md) and [research evidence](RESEARCH_EVIDENCE.md) for limitations.

## M7 — Dashboard, scoped local API and review sessions

Windows, Python 3.11.4. All 348 tests passed in 119.93 seconds, including eight new SDK, API, local review history and dashboard cases. The ten focused app tests passed. pip check succeeded. Both original locks and six outputs matched; M5 verified separately and the M6 report-lock regression passed. The protected original research files and standalone dashboard remain unchanged. The existing Starlette TestClient deprecation warning remains.

The final headless Chrome run exercised all three Streamlit workspaces, team feedback through the local FastAPI service, reconnecting from a separate browser client, a 390-pixel viewport, and the original standalone HTML app. No page errors were recorded. Playwright 1.66.1 was installed in a separate test environment. The main work used Sol Medium, with a final read-only Astra review identifying port-scoped credential reuse, oversized workloads and a model-version drift caveat. The corrections and revised browser checks passed. Team sessions use process-local retention and externally supplied grants; remote production identity, secure transport and persistent database infrastructure remain outside this research preview. See M7_WORKSPACE.md.

## M6 — Multimodal imaging and structured findings

Windows, Python 3.11.4. The complete suite ran 339 tests successfully in 117.43 seconds with the existing Starlette TestClient deprecation warning. The newly added M6 report-lock test was collected after that run and passed separately, for 340 distinct passing tests. The 16 focused imaging and multimodal cases passed in 11.80 seconds. Both original locks and all six outputs verified; the M5 lock and new M6 report lock verified. Protected v1.0.0 assets are unchanged.

The optional CPU imaging environment uses torch 2.15.0+cpu, MONAI 1.6.2, nibabel 5.5.0 and pydicom 3.0.2. Torch 2.16 was incompatible with MONAI's TorchScript imports and the earlier CPU version resolved the issue. Actual framework tests include native MONAI Dice/IoU comparisons. pip check succeeded. A separate pip-audit 2.10.1 scan of the ten new pinned imaging packages (base torch version 2.15.0 for advisory lookup) reported no known vulnerabilities; the earlier Pillow finding remains open. The optional imaging CI matrix is configured but has not run remotely.

The pinned public BAMF-AIMI archive yielded 55 evaluated MRI prediction/QA pairs, with two missing Enhancing Lesion declarations. The independent AI reviewer reproduced the Dice means and verified geometric Hausdorff distances against a patient-space nearest-neighbor calculation. The archive is ignored by Git and only aggregated agreement results are retained. The corrected report distinguishes AI-conditioned reviewed files from independently adjudicated reference labels, and records the automatic algorithm tags in the Enhancing Lesion QA channels. Synthetic vascular and structured finding tests passed; the independently labeled vascular and real VLM evaluations remain open. See M6_IMAGING_RESULTS.md.

## M5 — Intelligent oversight and robustness

Windows, Python 3.11.4. All 325 tests passed in 101.57 seconds, including thirteen new allocation, leakage, reproducibility, lock and synthetic study tests. pip check succeeded. Both original locks and all six outputs verified; the new M5 lock verified separately. Protected v1.0.0 assets are unchanged. The existing Starlette TestClient deprecation warning remains.

The prespecified synthetic study ran 550 summary comparisons across 24 independent batches per condition with fixed development and calibration streams. Independent AI review matched 30 sampled MILP objectives to an independent dynamic-programming oracle within 1e-8. Full fitted MILP reduced expected error versus random at budget 16 in all five synthetic conditions, though matched greedy intervals included zero and quality shift favored greedy on the realized panel. The stationary alarm experiment found substantial horizon-level false alarms, and the observable detectors were not reliable indicators of hidden error changes. See M5_RESULTS.md and the machine-readable summary. External clinical and site validation remain open.

## M1–M4 integration audit

Windows, Python 3.11.4. All 312 tests passed in 76.07 seconds, including eight new regression cases and the cross-module synthetic test. Both original locks and six outputs verified; protected research assets match v1.0.0. The previously observed Starlette warning remains. pip check succeeded. pip-audit found one known vulnerability in Pillow 13.0.0 with no listed patched release. See [the audit report](M1_M4_AUDIT.md) for reproductions, numerical checks, fixes, performance measurements and remaining limitations.

## M4 — Integrity, key custody and authenticated HPKE messages

Windows, Python 3.11.4. All 304 tests passed in 69.86 seconds, including thirteen new integrity, key serialization, protected message and benchmark tests. pip check found no broken dependencies. Both original locks and all six outputs verified. Protected research assets match v1.0.0. The existing Starlette TestClient deprecation warning remains.

The ML-DSA-65-signed ML-KEM-768 HPKE example delivered a 9,868-byte encrypted envelope between separate processes. Tests exercised tampering, malformed input, wrong recipient and contract, invalid ciphertext before a valid retry, rotation, revocation, same-slot replay across restarts, concurrent claims and encrypted PKCS#8 key loading. A read-only AI expert reviewed the method and final code. The checked-in benchmark report contains 30 measured repetitions for each of six algorithm paths. Independent security audit and authenticated remote deployment remain pending. See POST_QUANTUM_SECURITY.md.

## M3 — Differential privacy and persistent budget accounting

Windows, Python 3.11.4. All 291 tests passed in 79.72 seconds, including ten new mechanism, ledger and synthetic utility tests. Editable install with the dp extra succeeded and pip check found no broken dependencies. Both original locks and all six outputs verified. Protected research assets match v1.0.0. The existing Starlette TestClient deprecation warning remains.

The local release demo spent 500000 microepsilon units from a budget of 1000000. A separate invocation returned the identical stored release and budget. Tests exercised sensitivity, integer noise, conservative OpenDP privacy maps, exhaustion, concurrency, retries, rollback and undefined estimates. An independent AI expert reviewed the method and implementation. The utility study used public synthetic counts and a separate seeded sampler. Opacus was evaluated for future training, not installed. OpenDP's contrib vetting status, cross-site contribution enforcement and the separate BFV workflow remain documented limitations. See DIFFERENTIAL_PRIVACY.md.

## M2 — Data protection and encrypted sums

Windows, Python 3.11.4. All 281 tests passed in 77.08 seconds, including eight new local data-protection tests and four encrypted-round tests. Editable install with dev, app, crypto and secure extras succeeded and pip check found no broken dependencies. Both original locks and six outputs verified. Protected research assets have no changes relative to v1.0.0. The previously observed Starlette deprecation warning remains.

The TenSEAL BFV prototype ran with separate spawned processes for all three sites, the coordinator and the trustee. Encrypted pooled counts and metrics matched M1, including an unlabeled panel. Duplicate and missing participants, empty cohorts, excessive bounds, worker failure and timeout were exercised. An independent AI expert reviewed the threat model and implementation. An independent security audit of the backend and authenticated remote deployment remain pending. See SECURE_AGGREGATION.md for assumptions, sample byte counts and the Flower compatibility investigation.

## M1 — Federated evaluation on synthetic data

Windows, Python 3.11.4. All 269 tests passed in 22.09 seconds, including nine new federated regression cases. Both research locks and six saved outputs verified. The original data, configurations, results, figures, standalone dashboard and legacy experiments have no changes relative to v1.0.0. The installed Starlette TestClient emitted its existing httpx deprecation warning.

The three-site multiclass regression matches pooled SDK metrics and failure patterns. Additional parity cases cover all-unlabeled and constant outcomes. Two read-only critical expert reviews checked count definitions and test coverage. The reproducible synthetic example reports incoming JSON bytes and local and pooled estimates. See FEDERATED_EVALUATION.md for the contract and assumptions. Secure aggregation and privacy accounting remain M2 and M3 work.

## Phase 4 preview

Windows, Python 3.11.4, editable install with dev, app and crypto. pip check succeeded. With a fresh temporary directory, all 260 tests passed in 12.55 seconds, including the 211 original tests. Starlette warned that its test client is moving away from httpx. The installed CLI verified both locks and all six outputs. Built the 2.0.0a1 wheel and checked ZIP integrity. The Streamlit test exercised session feedback without a browser. The FastAPI test ran in process. No network service was deployed.

The original files changed relative to the tag are package metadata and exports, README, contributor guide, changelog and CI workflow. Other changes are additions. Optional CI and pip-audit are configured but remote runs remain unverified. Before release complete the checks in [ROADMAP.md](ROADMAP.md).

## Phase 3

256 Windows tests passed. Both locks and six outputs matched. Added synthetic mask and box tests, site table pooling, a noise experiment and optional library-based signature and key establishment trials. No new clinical dataset, live federated network, secure aggregation implementation or DP accounting. PyTorch and MONAI runtime interoperability remains unverified.

## Phase 2

252 Windows tests passed. Both locks and six outputs matched. Added review allocation, separate feedback and numeric window comparisons. The learned policy uses a development lookup table. The correlation policy ranks by conditional joint failure frequency, distinct from phi. Greedy allocation does not guarantee a global optimum. False alarms and delays need a known change time. No hospital drift or reviewer effectiveness has been established. The interactive front end follows separately.

## Phase 1

Windows Python 3.11.4. Editable install and pip check succeeded. 244 tests passed including all 211 baseline tests. Both locks and six outputs matched. Added adapters, validated records, SDK, classification, uncertainty, calibration and paired evaluation. Reports are descriptive. No validation on new clinical cohorts. Multilabel estimates are endpoint-specific. See AUDIT.md and RESEARCH_METHODOLOGY.md.
