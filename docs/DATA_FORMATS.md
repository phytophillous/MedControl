# Classification inputs

Use UTF-8 CSV with a unique header, JSON array, JSONL objects or an iterable of Python dictionaries or Prediction records. See [the synthetic fixture](../examples/predictions.csv). No image loading or automatic inference occurs.

| Field | Contract |
|---|---|
| case_id, task, agent_id, model_version | Required nonempty strings. Use synthetic keys. Each agent has one version and role per experiment. Use distinct aliases to compare versions. |
| role, label | agent or monitor (default agent). Independent endpoint name defaults to target. Use one row per endpoint for multilabel data. |
| n_classes | Integer from 2 through 10000, constant within endpoint. Default 2. |
| prediction, reference_label | Required predicted class and optional reference, integers from zero through n_classes minus one. Missing references are null, absent or empty CSV cells. No reference propagation. |
| probability, probabilities, logit | At most one. Probability and logit refer to class 1 in binary tasks. Vector in class order sums to one within 1e-8. Quote JSON arrays in CSV. |
| confidence, uncertainty | Optional unit scores. Higher confidence means more confident. Higher external uncertainty means less certain. Neither implies calibration. |
| timestamp | Optional timezone-aware timestamp. |

Provide the dataset name, license/version and split in the source argument or accompanying protocol. The default unspecified provenance is for exploration. Repeated case, endpoint and agent triples are errors. Different models may report different subsets. References supplied by multiple models must agree. Keep the original dataset and preprocessing code. The canonical SHA-256 covers sorted normalized records, excluding provenance. It detects data changes but does not authenticate a sender.

These inputs are separate from the locked paired-exam CSVs. Never reinterpret the saved model scores as calibrated probabilities.
