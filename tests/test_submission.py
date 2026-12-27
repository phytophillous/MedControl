import json
from pathlib import Path
import pytest
from medcontrol.evaluation import Submission, evaluate_submission


def test_submission():
    data = json.loads(Path("benchmarks/demo.json").read_text())
    report = evaluate_submission(Submission.model_validate(data))
    assert len(report["summary"]) == 18
    assert report["summary"][0]["versus_random_ci95"] is not None
    assert report["runs"][0]["false_alert_rate"] == .5
    json.dumps(report, allow_nan=False)
    data["batches"][0][0]["key"] = data["development"][0]["key"]
    with pytest.raises(ValueError):
        evaluate_submission(Submission.model_validate(data))
