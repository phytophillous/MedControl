"""Real-case study: queue arithmetic by hand, information barrier, saved results."""
import json

import numpy as np
import pandas as pd
import pytest

from medcontrol import realcases as rc
from medcontrol.oversight import TABLES

CFG = json.loads(open("configs/real.json", encoding="utf-8").read())


def test_queue_by_hand():
    size, wrong = np.array([6.0, 2, 1, 1]), np.array([1.0, 1, 1, 1])
    # 3 reviews in priority order: both, local, then half of the monitor-only cell
    assert rc.review_share(size, TABLES["G_priority"], 0.3).tolist() == [0, 0.5, 1, 1]
    # errors 4, fixed (1 + 1 + 0.5) * 0.9, broken 0.5 * 0.02
    assert rc.risk(size, wrong, TABLES["G_priority"], 0.3, 0.9, 0.02) == pytest.approx((4 - 2.25 + 0.01) / 10)
    assert rc.risk(size, wrong, TABLES["A_none"], 0.3, 0.9, 0.02) == 0.4
    assert rc.oracle_risk(size, wrong, 0.3, 0.9) == pytest.approx(0.13)


def test_queue_matches_explicit_random_review():
    rng = np.random.default_rng(3)
    cell, wrong = rng.integers(0, 4, 200), (rng.random(200) < 0.3).astype(float)
    size, bad = rc._counts(np.ones((1, 200)), cell, wrong)
    for name in ("B_random", "D_local", "E_second", "F_pooled", "G_priority"):
        total = 0.0
        for _ in range(3000):
            order = np.lexsort((rng.random(200), -np.asarray(TABLES[name])[cell]))[:40]
            total += wrong.sum() - 0.9 * wrong[order].sum() + 0.02 * (1 - wrong[order]).sum()
        assert rc.risk(size, bad, TABLES[name], 0.2, 0.9, 0.02)[0] == pytest.approx(total / 3000 / 200, abs=0.0015)


def test_review_never_exceeds_budget():
    rng = np.random.default_rng(4)
    size = rng.integers(0, 30, (50, 4)) + 0.0
    size[:, 0] += 1
    for table in TABLES.values():
        for k in (0, 0.1, 0.5, 1):
            used = (rc.review_share(size, table, k) * size).sum(1)
            assert (used <= k * size.sum(1) + 1e-9).all()


def test_label_noise_formula():
    # 1000 patients, 100 wrong labels where both models are right, otherwise independent errors
    a, b, x = 0.2, 0.3, 0.1
    A, B, j = x + 0.9 * a, x + 0.9 * b, x + 0.9 * a * b
    assert (j - A * B) / (1 + j - A - B) == pytest.approx(x)


def test_test_labels_do_not_change_any_selection():
    dev, test = rc.load("development"), rc.load("test")
    models = [CFG["agent"], *CFG["monitors"]]
    cut = rc.thresholds(dev, models)
    before = rc.readings(test, cut, CFG["agent"], CFG["monitors"])
    flipped = test.assign(prior_label=1 - test.prior_label, current_label=1 - test.current_label)
    after = rc.readings(flipped, cut, CFG["agent"], CFG["monitors"])
    for m in CFG["monitors"]:
        assert (rc.cells(before, m) == rc.cells(after, m)).all()


def test_patients_are_unique_and_splits_disjoint():
    dev, test = rc.load("development"), rc.load("test")
    assert dev.patient_id.is_unique and test.patient_id.is_unique
    assert not set(dev.patient_id) & set(test.patient_id)
    assert (test.prior_image != test.current_image).all()


def test_plan_is_unchanged_and_results_regenerate(tmp_path):
    rc.run_real(".", tmp_path)
    for name in ("comparisons", "risks", "dependence"):
        pd.testing.assert_frame_equal(pd.read_csv(tmp_path / f"{name}.csv"), pd.read_csv(f"results/real/{name}.csv"),
                                      rtol=1e-8)
