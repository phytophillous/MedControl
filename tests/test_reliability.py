"""Hand-computed examples and undefined denominators."""
import math

import pytest

from medcontrol.core.schemas import Prediction
from medcontrol.reliability import classify, compare


def records(y, pred, **fields):
    return [Prediction(case_id=str(i), agent_id="a", model_version="1",
                       task="toy", reference_label=t, prediction=p,
                       **{k: v[i] for k, v in fields.items()})
            for i, (t, p) in enumerate(zip(y, pred))]


def test_classification():
    rows = records([0, 0, 1, 1], [0, 1, 0, 1], probability=[.1, .6, .4, .9])
    m = classify(rows, 2)
    for name in ("sensitivity", "specificity", "recall", "precision", "f1", "balanced_accuracy"):
        assert m[name] == .5
    assert m["auroc"] == .75
    assert m["auprc"] == pytest.approx((1 + 2/3)/2)
    assert m["brier_score"] == pytest.approx(.185)
    assert m["ece"] == pytest.approx(.25)
    assert m["calibration_curve"][0]["count"] == 2
    assert m["aurc"] == pytest.approx(.25)
    assert len(m["risk_coverage"]) == 2


def test_ties_and_missing():
    m = classify(records([0, 1, None], [0, 0, 1], logit=[2, 2, 3]))
    assert m["auroc"] == m["auprc"] == .5
    assert m["brier_score"] is None and m["labeled"] == 2
    assert m["precision"] is None and m["f1"] == 0
    m = classify(records([1], [1], confidence=[.8]))
    assert m["auroc"] is m["auprc"] is m["balanced_accuracy"] is m["ece"] is None
    assert m["mean_confidence_uncertainty"] == pytest.approx(.2)
    assert classify(records([None], [0]))["error_rate"] is None


def test_multiclass():
    rows = records([0, 2], [0, 1], n_classes=[3, 3],
                   probabilities=[[1, 0, 0], [0, .5, .5]])
    m = classify(rows)
    assert m["by_class"]["2"]["recall"] == 0
    assert m["by_class"]["1"]["auroc"] is None
    assert m["brier_score"] == .25
    assert m["mean_entropy"] == pytest.approx(math.log(2)/2)


def test_errors_are_different_quantities():
    a = records([0]*4, [1, 1, 0, 0])
    b = records([0]*4, [1, 0, 1, 0])
    m = compare(a, b[::-1])
    assert m["joint_error"] == .25 and m["error_overlap"] == pytest.approx(1/3)
    assert m["error_correlation"] == 0
    assert m["p_monitor_given_agent"] == m["p_agent_given_monitor"] == .5
    assert m["disagreement"] == .5
    assert compare(a, records([0]*4, [0]*4))["error_correlation"] is None
    assert compare(a, [])["joint_error"] is None


@pytest.mark.parametrize("bins", [True, -1, 0, 2.5])
def test_bad_bins(bins):
    with pytest.raises(ValueError):
        classify(records([1], [1]), bins)
