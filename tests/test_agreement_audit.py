"""Exploratory agreement audit: arithmetic by hand, patient-level simulation, saved results."""
import importlib.util

import numpy as np
import pandas as pd
import pytest

from medcontrol import realcases as rc

spec = importlib.util.spec_from_file_location("agreement_audit", "scripts/agreement_audit.py")
aa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aa)


def test_margin():
    assert aa.margin(0.5, 100, 10**9) == pytest.approx(0.098, abs=1e-4)
    assert aa.margin(0.2, 50, 50) == 0  # a full census leaves no sampling error


def test_audit_risk_by_hand():
    size, wrong, table = [6, 2, 1, 1], [1, 1, 1, 1], (0, 2, 1, 3)
    # 3 reviews, 1 audited: agreements hold 2 errors in 7. The other 2: cell 3, then half of cell 1.
    p = 2 / 7
    expected = (4 - 0.9 * (1 + 0.5) + 0.02 * 0.5 - (0.9 * p - 0.02 * (1 - p))) / 10
    assert aa.audit_risk(size, wrong, table, 0.3, 1, 0.9, 0.02) == pytest.approx(expected)
    with pytest.raises(ValueError, match="overlap"):
        aa.audit_risk(size, wrong, table, 0.9, 1, 0.9, 0.02)
    with pytest.raises(ValueError, match="fit"):
        aa.audit_risk(size, wrong, table, 0.3, 4, 0.9, 0.02)


def test_matches_simulated_patients():
    rng = np.random.default_rng(6)
    cell = np.repeat(np.arange(4), [120, 50, 40, 30])
    wrong = rng.random(240) < np.array([0.15, 0.5, 0.2, 0.7])[cell]
    agree, total = np.flatnonzero(np.isin(cell, [0, 2])), []
    for _ in range(4000):
        audit = rng.choice(agree, 12, replace=False)
        queue = np.r_[rng.permutation(np.flatnonzero(cell == 3)), rng.permutation(np.flatnonzero(cell == 1))][:36]
        x = np.r_[audit, queue]
        total.append(wrong.sum() - 0.9 * wrong[x].sum() + 0.02 * (~wrong[x]).sum())
    size, bad = np.bincount(cell, minlength=4), np.bincount(cell, weights=wrong, minlength=4)
    assert aa.audit_risk(size, bad, (0, 2, 1, 3), 0.2, 12, 0.9, 0.02) == pytest.approx(np.mean(total) / 240, abs=0.001)


def test_saved_results_and_locked_baseline():
    now, saved = aa.study(), pd.read_csv("results/exploratory/agreement_audit.csv")
    pd.testing.assert_frame_equal(now, saved, check_exact=False, rtol=1e-8)
    locked = pd.read_csv("results/real/risks.csv")
    locked = locked[(locked.protocol == "H_benefit") & (locked.budget == 0.2)].set_index("monitor").risk
    none = now[now.audit_reviews == 0].set_index("monitor").wrong_release_rate
    assert none.to_dict() == pytest.approx(locked.to_dict())
