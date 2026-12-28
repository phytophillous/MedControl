# Integration audit before M5

Scope: the M1 federated count contract, M2 local data protection and BFV sum, M3 patient-level private releases, and M4 signed manifests and protected messages. Reviewed against the M1–M4 roadmap and original locked research. The baseline was commit e942888 with 304 passing tests. The engineering debugger (GPT-6.2 Sol) and independent scientific reviewer (GPT-6.3 Astra) made read-only inspections and reproduced findings before the integration changes.

## Findings and corrections

| Severity | Finding | Correction and regression evidence |
|---|---|---|
| Medium | ResearchStore held a non-reentrant lock while consuming a caller's iterator. A callback reading an existing artifact blocked indefinitely. Slow iterators could also block unrelated audit and read operations. | Authorize before consuming the input; compute outside the lock and reacquire it for retention, audit and commit. Grants are fixed for the lifetime of the store. A threaded regression exercises an iterator that reads an existing artifact. |
| Low | Rounded floating-point marginal probabilities caused phi to exceed 1 for valid cells (1, 0, 0, 168) and to become undefined for (1, 0, 0, 10^18-1). | Use exact integer determinants and marginal counts in the shared preview dependence helper. The estimand remains Pearson correlation of binary error indicators. Exhaustively compare 4,096 small tables and check large constant and imbalanced cases. The original locked evidence module remains untouched. |
| Low | A deeply nested malformed plaintext site payload escaped as RecursionError. | Normalize the exception to the documented ValueError path, consistent with protected envelope parsing. Test nested JSON rejection. |
| Low | M2 validated site mappings during preflight but sent the original dictionary to the worker, which could fail when hashing the roster. Invalid timeout types could also escape or be accepted. | Dispatch normalized SiteCohort records and validate finite numeric timeout types. Verify mapping-based encrypted aggregation, and reject boolean and string timeouts. |
| Medium | An existing PrivacyLedger handle cached its configured budget but did not check whether the database file had been replaced. A newly initialized file could be used accidentally with stale scope or budget metadata. | Recheck the original scope, fixed budget and fingerprint key in the same read or write transaction. Test a new replacement file and reject both budget reads and releases. An older copy containing the same fingerprint key remains an administrative rollback risk. |
| Low | The OpenDP constructor enables the contrib feature globally within the invoking process. Other OpenDP users in that process would see that setting. | Document the effect in the M3 guide and advise isolating the release process where other restricted OpenDP workflows coexist. |

Model ordering was also checked. The M1 contract uses explicit first/second order, while SDK pair ordering uses role and alias. The reversal regression checks both conditionals, both marginal rates and both off-diagonal cells.

## Cross-module integration

The new synthetic integration test uses three sites with 2, 3 and 4 cases. It checks site-scoped authorization, minimization, signed encrypted delivery, replay rejection, plaintext pooling, BFV pooled parity, and a separately bounded patient-level private release with persisted retry and exhaustion. Exact synthetic count equality is checked inside the test. The exact M1 and M2 results are not published together with a private release in a real workflow.

These are separate, complementary prototype paths. HPKE transport reveals individual counts to the receiving coordinator. BFV computation uses a trusted noncolluding trustee. M3 assumes a trusted curator with verified one-patient-per-cell contribution bounds, and does not infer a privacy guarantee from an exact aggregate alone. The tests do not establish an integrated remotely deployed privacy protocol.

The independent scientific reviewer additionally checked every integer 2x2 table with cell counts 0 through 7 against an independent determinant/ratio oracle and directly verified a three-vector BFV sum at 516,096, the maximum permitted aggregate for three sites using the specified integer bound. Existing M4 tests cover invalid ciphertext before valid delivery, current-key verification, rotation, durable replay and concurrent claims. These reviews were performed by AI agents, with no external security auditor or clinical validator.

## Dependencies and vulnerability scan

The Windows Python 3.11 preview dependency pins passed pip check. A separate environment ran pip-audit 2.10.1 against all 62 entries of requirements-extras-win311.txt with dependency resolution disabled because the list is pinned. One known vulnerability was reported, in Pillow 13.0.0 (CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9). The advisory covers a crash in ImageMath integer division or modulo for certain crafted inputs. No direct ImageMath calls were found in the repository. The public advisory listed no patched release at audit time, so the existing pin was retained and the finding stays open. Do not ignore the vulnerability in release CI. Recheck a patched release when available, especially before extending medical image processing. See [GitHub advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). The scan covers the pinned local preview dependencies, excluding separately optional torch and medical-imaging stacks.

## Remaining release limitations

Actual institutional consent and deduplication, independent security audit, remotely provisioned identities and key custody, trustee independence, durable centralized trust configuration, reviewed DP backend, rollback-resistant ledgers, third-party asset licenses, and external clinical validation remain open. No high-severity numerical or accounting error was identified under the documented research assumptions. Revisit these items at M8 and before handling sensitive real-world data.

## Performance and final regression

Local spot measurements on Windows Python 3.11.4 used 1,000 and 10,000 synthetic patients, two binary model predictions per patient, one site, and a fresh ledger for each private release at epsilon 0.5. Inputs and ledger creation were outside the timed interval. OpenDP was warmed once. Three measured repetitions per size, with tracemalloc active, gave:

| Patients | Local minimize, count and aggregate median seconds | Local Python peak bytes, median | Private release median seconds | Release Python peak bytes, median |
|---:|---:|---:|---:|---:|
| 1,000 | 0.083 | 3,933,440 | 0.026 | 874,368 |
| 10,000 | 1.107 | 42,178,408 | 0.162 | 7,606,479 |

This is a spot check of Python allocations during the specified operations, excluding native allocations, preconstructed input memory, BFV worker memory and network overhead. The M2 ciphertext measurements and M4 repeated benchmark remain in their separate guides. Larger clinical workloads and sustained concurrency require their own measurements.

Post-correction targeted tests yielded 48 passes in 31.57 seconds. The complete Windows suite yielded 312 passes in 76.07 seconds, with the existing Starlette TestClient deprecation warning. The eight additional regression cases include the cross-module synthetic integration. Both original locks and six saved outputs passed medcontrol verify. Configurations, results, datasets, figures, legacy experiments and the standalone dashboard match v1.0.0. pip check succeeded. The dependency vulnerability finding remains separate from the passing functional tests.
