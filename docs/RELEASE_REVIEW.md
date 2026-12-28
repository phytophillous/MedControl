# MedControl 2.0 release candidate review

Research release review, 2026-12-28. This review covers M8A (scientific and technical audit), M8B (documentation and packaging), the RC2 image and dependency follow-up, and preparation of the first public research release 2.0.0. The preserved local research baseline is tagged `v1.0.0`.

## Scientific and technical findings

- Independent AI review reproduced all 13 original X-ray comparisons, 144 risks, six dependence rows and threshold/order/label-mix information. Development/test patient counts are 600/1,424, with no overlapping patient keys. The original reviewer budget permits fractional expected reviews, and intervals are conditional on fixed development thresholds.
- Corrected the interpretation of the original label-noise sensitivity scenario and the scope of the disagreement and queue formulas. Locked implementations, configurations, datasets and results are preserved. See [REAL_CASES.md](REAL_CASES.md) and [RESEARCH_EVIDENCE.md](RESEARCH_EVIDENCE.md).
- M5 source and configuration lock passed; the report contains 550 combinations. All paired full MILP versus matched greedy intervals include zero. M6 source, result and cached source archive digests matched; the evidence is AI-to-QA agreement. See the [M5](M5_RESULTS.md) and [M6](M6_IMAGING_RESULTS.md) reports.
- The [RC evidence manifest](../configs/RC1_EVIDENCE_SHA256.json) records 24 SHA-256 digests of saved reports, public scores and original study locks, including the M5 output and X-ray test scores that the original prospective locks deliberately excluded. CRLF line endings are normalized to LF, as in the original lock verification, so Git archives and Windows checkouts agree. This retrospective integrity record does not change the original preregistration.
- Fixed a local review queue history error: canonical manifests are order-independent but the first, seeded random and tie-sensitive queues depend on eligible draft order. A separate order digest prevents stale feedback being restored for a changed queue. Regression coverage preserves the original session when returning to its order.
- A heuristic scan of the 451 previously tracked paths found no common credential-shaped strings. PEM marker matches were implementation/test literals. The original NIH public patient/image keys and images are intentionally retained. The scan cannot certify absence of secrets or anonymity. No source DICOM or NIfTI archive is tracked.
- M1–M4 use explicitly separate local trust paths. Independent external security review, remote deployment, patient contribution enforcement across actual sites and rollback-resistant accounting are outstanding.

## Rights and security checks

- NIH data provider and attribution requirements were checked against the [dataset documentation](https://docs.cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest). Source link, article citation and NIH Clinical Center acknowledgment are recorded in [REAL_CASES.md](REAL_CASES.md).
- The dashboard photograph matches the Pexels image CDN copy (1200 by 1800 pixels; resized RGB correlation 0.999875). The [Pexels License](https://www.pexels.com/license/) allows app use subject to its restrictions. The landing page returned HTTP 403; photographer attribution is from the owner-supplied filename. See [third-party material](../THIRD_PARTY.md) for all retained attribution and terms.
- Fresh pip-audit scan of 62 pinned Windows non-imaging dependencies on 2026-12-28 reported one finding, no skipped dependencies. Pillow 13.0.0 has [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9), a moderate ImageMath crash advisory with no patched release listed. No direct ImageMath calls were found. The pin remains open and CI must continue reporting the finding. The prior 10-package imaging-specific scan had zero findings. Dependency scans are limited to the versions and databases queried.

### Follow-up review of images and Pillow

The official Pexels license permits use in applications and makes photographer credit optional. The supplied credit and source URL are retained; the inability to inspect the photographer profile does not prevent app use under those terms. The 240 NIH thumbnails were checked against the exact sampled test image identifiers, and the project-generated plots and Research Lab screenshot were inventoried. See [third-party material](../THIRD_PARTY.md).

Pillow's [upstream fix](https://github.com/python-pillow/Pillow/pull/10641) has been merged. The [official advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) still lists no patched release and [PyPI](https://pypi.org/project/pillow/) lists 13.0.0 as the latest published version at review time. The issue is limited to ImageMath integer division/modulo with particular operands. A source scan found no use of that API in MedControl or the installed Matplotlib, Streamlit, PyTorch, MONAI and pydicom Python sources. The only direct Pillow use in the repository is the preserved public-data download/thumbnail scripts, which use image decoding, conversion, resizing and saving. The API and research dashboard accept model records and aggregate data rather than image-processing requests.

For the local research preview, retain the tested dependency and restrict usage to the approved inputs described in the existing threat model. The dependency vulnerability remains open and must remain visible in pip-audit and CI. Install the official patched release when available, update the active preview pins and repeat installation, functional and dependency checks. This exposure assessment does not establish safety for arbitrary third-party extensions or untrusted image processing.

RC2 verification repeated the dependency scan (62 packages, one Pillow advisory, zero skipped entries and no fix version listed) and all 349 tests (123.72 seconds, existing Starlette warning). The original two locks and six outputs, all 24 evidence digests and pip check passed.

## Distribution and verification

The wheel contains the installable SDK, mathematical engine and CLI. The full source checkout or source distribution provides the preserved studies, assets, examples, apps, tests and reports. The source distribution excludes local caches and developer environments. The local Git source archive contains tracked files only. Distribution artifact hashes are recorded alongside the artifacts.

Remote CI is configured for Windows and Ubuntu, with optional imaging and dependency checks. No remote run is available in this local checkout. The development log records the local release checks.

Windows Python 3.11.4 full optional environment: 349 tests passed in 101.25 seconds, including the 211 original tests and the reordered-queue regression. One existing Starlette TestClient deprecation warning remains. `pip check`, original two locks and six outputs, M5 separate lock and M6 regression all passed. Protected original research files and dashboard are unchanged relative to `v1.0.0`.

A newly created Windows Python 3.11 virtual environment installed the pinned core development dependencies and the built wheel. From the extracted source distribution, the installed SDK evaluated the synthetic example, optional-module imports succeeded without their optional backends, `medcontrol simulate` ran, `medcontrol verify` checked both locks and six outputs, `pip check` passed and three targeted SDK/history tests passed. The installed package path was in the clean environment's site-packages directory. Archive inspection found all 46 package Python modules in the wheel and verified all 24 evidence digests in the source distribution.

## Remaining release limitations

The candidate is suitable for approved-public/synthetic research review. Before a stable public release, rerun hosted CI and dependency checks and upgrade Pillow when an official patched release is available. Third-party image usage terms are documented. Real institutional data require independent security review and access, retention and key management infrastructure. New clinical evidence is required for independent MRI references, vascular models, structured language panels, hospital/temporal shifts and human reviewer outcomes. The candidate makes no clinical effectiveness or regulatory compliance claim.
