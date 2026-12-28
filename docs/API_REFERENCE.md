# SDK

## Optional local API

Install the app extra. Start from a trusted local shell with a random secret supplied through the environment and Uvicorn access logging disabled. The factory accepts a bearer token to role mapping and an audit callback. Rotate secrets outside this process.

```python
import os
import uvicorn
from medcontrol.api import create_app

app = create_app({os.environ["MEDCONTROL_TOKEN"]: "researcher"}, audit=print)
uvicorn.run(app, host="127.0.0.1", access_log=False)
```

Send Authorization Bearer credentials on every request including /openapi.json and /docs. The API accepts legacy reader/researcher role strings for one default team, or `TeamGrant(team_id=..., role=...)` for independent team scopes. Readers may access own-team aggregate reports and experiment settings, researchers may create and evaluate resources, and reviewers may access and record feedback in their own team's review queues. Reader credentials do not expose case-level review data. Only use synthetic or approved public data. Resources expire at a fixed retention time (default 3,600 seconds) and are stored only in process memory, with a default global cap of 100 resources. The audit callback receives method, role, route template and status. Default input limit is 1 MB and actual incoming bytes are bounded. See [research workspaces](M7_WORKSPACE.md) for example launch commands.

1. POST /models registers standalone agent_id, model_version and role metadata. Prediction records remain self-contained.
2. POST /datasets accepts an object with source and rows, returning id.
3. POST /experiments accepts dataset_id and bins. GET /experiments/{id} returns that configuration.
4. POST /evaluations accepts experiment_id. GET /reports/{id} returns the resulting aggregate evaluation.
5. POST /federated/evaluations accepts contract, payloads (serialized site summaries) and optional allow_partial; POST /benchmarks/evaluations accepts a validated Submission. Both return report IDs.
6. POST /reviews accepts dataset_id, label, agent, monitor, budget, optional policy and seed. GET /reviews/{id} returns status; GET /reviews/{id}/next returns revision, item and class count. POST /reviews/{id}/feedback accepts revision and a Feedback object. A stale revision yields HTTP 409. GET /reviews/{id}/history and /export return feedback independently of original predictions.

Unknown or out-of-team resources return HTTP 404. Forbidden roles return 403, missing credentials 401, invalid inputs 422, and excessive request bodies 413. Session capacity exhaustion returns 429. Review decisions use opaque review aliases and preserve the original dataset and reference labels.

## Python

MedControl.load_data(data, source=...) accepts [these formats](DATA_FORMATS.md). Experiment.rows is immutable. Experiment.manifest records provenance and versions. Call register_model(name, adapter) with an object implementing predictions() that yields records. collect(*names, source=...) executes registered adapters locally.

evaluate(experiment, metrics=None, bins=10) returns Results with manifest and endpoints. report() returns JSON and export(path) writes it. Metric selection filters report fields while retaining counts and pattern metadata. See [methods](RESEARCH_METHODOLOGY.md).

simulate(condition, protocols, budget, seed, batches, tables=None) wraps the paired simulator. Supply a scenarios.Condition and protocol names such as A_none and B_random. Fit H tables on development batches only. Residual risk requires a release and review mechanism.

[1.0 functions](V1_API.md) remain available.

## Multi-site evaluation

The optional research workflow in `medcontrol.federated` accepts serialized site-level paired error summaries under a shared round contract. See [the multi-site guide](FEDERATED_EVALUATION.md) for a runnable example and interpretation.

The `medcontrol.differential_privacy` module provides `PatientPair`, `PrivacyLedger.release` and `PrivacyLedger.budget` for one-patient-per-cell noisy releases under an explicit trusted-curator scope. See [the private release guide](DIFFERENTIAL_PRIVACY.md) for setup, reproducible examples and accounting assumptions.

The optional `medcontrol.integrity`, `medcontrol.key_storage` and `medcontrol.secure_messages` modules provide signed artifact verification, trusted signing-key rotation, durable replay rejection, encrypted PKCS#8 export and HPKE-protected site messages. See [the post-quantum guide](POST_QUANTUM_SECURITY.md) for entry points and local examples.

For advanced oversight, `medcontrol.review.advanced.fit_logistic` returns a development-only LogisticHistory with predict(cases). Pass its RiskEstimate values and ReviewerProfile objects into allocate_cost_aware with an integer budget and a greedy, joint_greedy or milp method. The `medcontrol.evaluation.m5` module provides load_study, verify_study_lock and run_study for the prespecified synthetic study. See [M5 results](M5_RESULTS.md).

M6 adds `medcontrol.integrations.imaging.evaluate_segmentation` and load_nifti for aligned 3D external outputs, `medcontrol.evaluation.dicom_seg.compare_dicom_seg` for linked binary DICOM-SEG frames, and task-specific evaluate_detection and evaluate_findings functions. See [imaging formats and usage](IMAGING.md) and [public MRI results](M6_IMAGING_RESULTS.md).
