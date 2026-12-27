# Contributing a benchmark

Copy [demo.json](../benchmarks/demo.json) and describe the license, source revision, endpoint definition, model versions, patient split, independence of batches, selection rules, shift conditions and reviewer assumptions. Include only synthetic records in pull requests. For approved external data submit a reproducible loader and aggregate report instead. Avoid sharing identifiers. Do not mix tasks or compare unmatched cohorts.

```python
from pathlib import Path
import json
from medcontrol.evaluation import Submission, evaluate_submission

plan = Submission.model_validate_json(Path("benchmarks/demo.json").read_bytes())
result = evaluate_submission(plan)
Path("benchmark.json").write_text(json.dumps(result, indent=2, allow_nan=False))
```

Each independent batch has its own cost budget. Each panel has one draft and monitor. Freeze uncertainty transformations before testing. Joint and learned rates use development data only. Disagreement defines an alert across every policy. A false alert is a correct draft among alerts, distinct from an unnecessary review. Report equal-weight mean batch risk, policy minus random and 95% paired percentile intervals from 5000 whole-batch resamples. Intervals assume independent batches and are unreliable with few batches. One batch yields null. The synthetic demo tests arithmetic only.

Vary reviewer correction and induced errors, costs, budget and seed in separate configurations. Use SDK evaluation on matched probability records for calibration. Do not interpret uncertainty as probability. Retain the original plan with its digest. Timing fields vary between runs. Submit protocol, tests, machine-readable summaries, software versions and negative results. See [policy notes](OVERSIGHT.md).
