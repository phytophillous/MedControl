from pathlib import Path
from hashlib import sha256
import json

import numpy as np
import pytest

from medcontrol.evaluation.m5 import (Panel, Study, evaluate_assignments, generate,
                                     load_study, route_panel, run_study, verify_study_lock)
from medcontrol.review import Case, fit
from medcontrol.review.advanced import ReviewerProfile, RiskEstimate, allocate_cost_aware, fit_logistic


CONFIG = Path("configs/m5_synthetic.json")


def test_frozen_m5_manifest():
    verify_study_lock(CONFIG,"configs/M5_LOCK.json")


def test_study_lock_rejects_modified_file(tmp_path):
    configs = tmp_path / "configs"
    configs.mkdir()
    config = configs / "toy.json"
    config.write_text("original",encoding="utf-8")
    lock = configs / "M5_LOCK.json"
    lock.write_text(json.dumps({"version":1,"files":{
        "configs/toy.json":sha256(b"original").hexdigest()}}),encoding="utf-8")
    verify_study_lock(config,lock)
    config.write_text("changed",encoding="utf-8")
    with pytest.raises(ValueError,match="changed"):
        verify_study_lock(config,lock)


def test_hidden_intervention_preserves_observable_detector_inputs():
    study = load_study(CONFIG)
    stable = generate(study.scenarios[0], 10, 200, "a")
    hidden = generate(study.scenarios[3], 10, 200, "b")
    np.testing.assert_array_equal(stable.quality,hidden.quality)
    assert [c.uncertainty for c in stable.cases] == [c.uncertainty for c in hidden.cases]
    assert [c.shift for c in stable.cases] == [c.shift for c in hidden.cases]
    assert set(stable.references).isdisjoint(hidden.references)


def test_joint_priority_is_separate_from_draft_error_gain():
    cases = [Case("a",0,1,.5), Case("b",0,0,.5)]
    risk = [RiskEstimate(key="a",p_error=.8,p_joint=.1),
            RiskEstimate(key="b",p_error=.5,p_joint=.5)]
    profiles = [ReviewerProfile(name="r",sensitivity=.9,induced=.02,capacity=1)]
    draft = allocate_cost_aware(cases,risk,profiles,1,method="greedy")
    joint = allocate_cost_aware(cases,risk,profiles,1,method="joint_greedy")
    assert draft[0].key == "a"
    assert joint[0].key == "b"
    assert joint[0].objective_gain == pytest.approx(.45)
    assert joint[0].expected_gain == pytest.approx(.44)


def test_reviewer_specific_outcomes_and_truth_barrier():
    study = load_study(CONFIG)
    train = generate(study.scenarios[0], 123, 40, "development")
    panel = generate(study.scenarios[0], 124, 10, "test")
    history = fit(list(train.cases),train.references)
    fitted = {"full":fit_logistic(train.cases,train.references)}
    before = route_panel(panel.cases,history,fitted,study.reviewers,4,0)
    altered = Panel(panel.cases,{key:(value+1)%3 for key,value in panel.references.items()},panel.quality)
    after = route_panel(altered.cases,history,fitted,study.reviewers,4,0)
    assert {k:v[0] for k,v in before.items()} == {k:v[0] for k,v in after.items()}
    simple = Panel((Case("wrong",0,1,.5),Case("right",1,1,.1)),
                   {"wrong":1,"right":1},np.ones(2))
    result = evaluate_assignments(simple,[("wrong","reviewer-a"),("right","reviewer-b")],
                                  study.reviewers,2)
    assert result["residual_risk"] == pytest.approx((1-.92+.05)/2)
    assert result["expected_induced_errors"] == .05
    with pytest.raises(ValueError):
        evaluate_assignments(simple,[("wrong","reviewer-a"),("wrong","reviewer-b")],
                             study.reviewers,2)


def test_small_study_is_reproducible_except_timing():
    config = load_study(CONFIG).model_dump()
    config.update(cases_per_batch=10,development_batches=4,development_folds=2,
                  test_batches=2,calibration_windows=4,trajectories=2,
                  windows_per_trajectory=4,change_window=2,budgets=(0,4),
                  bootstrap_resamples=20,scenarios=(config["scenarios"][0],config["scenarios"][1]))
    study = Study.model_validate(config)
    first, second = run_study(study), run_study(study)
    for report in (first,second):
        for row in report["runs"] + report["summary"]:
            row.pop("elapsed_s")
        for row in report["runs"]:
            assert row["cost"] <= row["budget"]
            if row["budget"] == 0:
                assert row["reviewed"] == 0
    assert first == second
    assert len(first["development_cv"]) == 10
    assert len(first["detection"]) == 4
    assert all(r["null_any_alarm"] is not None for r in first["detection"]
               if r["scenario"] == "stationary")
