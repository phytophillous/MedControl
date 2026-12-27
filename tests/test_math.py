"""Mathematical correctness: hand-worked examples, exact formulas and enumeration."""
import itertools
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from medcontrol import theory
from medcontrol.evidence import dependence, frechet_bounds, joint_from_phi, joint_table
from medcontrol.experiments import corrected_pilot, load_config
from medcontrol.oversight import TABLES, expected_gain
from medcontrol.scenarios import Condition
from medcontrol.simulation import evaluate, generate

ROOT = Path(__file__).parents[1]
PERFECT = dict(s_local=1.0, s_inherited=1.0, f=0.0)


def test_original_pilot_reproduces_exactly():
    legacy = ROOT / "experiments" / "legacy"
    out = subprocess.run([sys.executable, "-I", str(legacy / "pilot.py")], capture_output=True, text=True, check=True)
    saved = json.loads((legacy / "pilot.json").read_text())
    assert json.loads(out.stdout)["expected_counts"] == saved["expected_counts"]


def test_exact_engine_reproduces_original_pilot():
    saved = json.loads((ROOT / "experiments/legacy/pilot.json").read_text())["expected_counts"]
    ours = corrected_pilot(load_config(ROOT / "configs/locked.json"))["original_confounded"]
    for key, row in saved.items():
        world, k = key[:-1], key[-1]
        for policy, (escaped, *_) in row.items():
            assert ours[world]["expected_wrong_releases"][f"k={k}"][policy] == pytest.approx(escaped, abs=1e-12)


def test_original_pilot_was_confounded_and_the_corrected_one_is_not():
    p = corrected_pilot(load_config(ROOT / "configs/locked.json"))
    old = {w["dependence"]["monitor_error"] for w in p["original_confounded"].values()}
    new = {w["dependence"]["monitor_error"] for w in p["corrected_matched"].values()}
    assert old == {0.1, 0.2} and new == {0.2}
    assert len({w["dependence"]["joint_error"] for w in p["corrected_matched"].values()}) == 5


def test_protocol_unit_example():
    """Design 0.2: D = (1.2 - 2/3) / 40 for the clean-pool fixture with perfect review."""
    r = {h: theory.exact_errors(Condition(overlap=h, pool="clean", **PERFECT), "G_priority", 8)["residual_risk"] for h in (1, 3)}
    assert r[3] - r[1] == pytest.approx((1.2 - 2 / 3) / 40, abs=1e-12)


@pytest.mark.parametrize("p,s,f,g", [(1, 1, 0, 1), (0, 1, .1, -.1), (.2, .9, .02, .164), (.5, 0, 0, 0)])
def test_expected_gain(p, s, f, g):
    assert expected_gain(p, s, f) == pytest.approx(g)


def test_gain_equals_change_in_expected_errors():
    p, s, f = .3, .8, .1
    after = p * (1 - s) + (1 - p) * f
    assert p - after == pytest.approx(float(expected_gain(p, s, f)))


def test_ranking_by_gain_is_optimal_for_equal_costs():
    rng = np.random.default_rng(0)
    for _ in range(50):
        g, k = rng.normal(size=8), int(rng.integers(0, 9))
        best_fixed = max(sum(c) for c in itertools.combinations(g, k))
        assert np.sort(g)[::-1][:k].sum() == pytest.approx(best_fixed)
        best_max = max(sum(c) for j in range(k + 1) for c in itertools.combinations(g, j))
        top = np.sort(g)[::-1][:k]
        assert top[top > 0].sum() == pytest.approx(best_max)


def test_ranking_by_gain_fails_with_unequal_costs():
    """Documented counterexample: gains 6,5,5 with costs 3,2,2 and budget 4."""
    gain, cost = [6, 5, 5], [3, 2, 2]
    greedy = 6                                   # takes the first item, then nothing fits
    best = max(sum(gain[i] for i in c) for r in range(4) for c in itertools.combinations(range(3), r)
               if sum(cost[i] for i in c) <= 4)
    assert best == 10 > greedy


@pytest.mark.parametrize("bad", [dict(p=1.2, s=1, f=0), dict(p=.5, s=-.1, f=0), dict(p=.5, s=1, f=2)])
def test_expected_gain_rejects_non_probabilities(bad):
    with pytest.raises(ValueError):
        expected_gain(**bad)


@pytest.mark.parametrize("a,b", [(.2, .2), (.7, .6), (0, .3), (1, .4), (0, 0)])
def test_joint_table_keeps_marginals_over_the_whole_feasible_range(a, b):
    lo, hi = frechet_bounds(a, b)
    for j in np.linspace(lo, hi, 7):
        t = joint_table(a, b, j)
        assert (t >= -1e-12).all() and t.sum() == pytest.approx(1)
        assert t[1].sum() == pytest.approx(a) and t[:, 1].sum() == pytest.approx(b)


def test_infeasible_dependence_is_rejected():
    with pytest.raises(ValueError):
        joint_table(.2, .1, .15)
    with pytest.raises(ValueError):
        joint_from_phi(.2, .05, .9)
    with pytest.raises(ValueError):
        Condition(n_monitor=2, overlap=3)


def test_dependence_measures_by_hand_and_degenerate():
    d = dependence(.2, .2, .1)
    assert d["phi"] == pytest.approx(.06 / .16) and d["p_monitor_given_agent"] == pytest.approx(.5)
    assert d["jaccard"] == pytest.approx(1 / 3)
    assert dependence(.2, .3, .06)["phi"] == pytest.approx(0)
    z = dependence(0, .2, 0)
    assert math.isnan(z["phi"]) and math.isnan(z["p_monitor_given_agent"])
    assert joint_from_phi(.2, .2, .375) == pytest.approx(.1)


def test_exact_engine_against_brute_force_enumeration():
    """Enumerate every review set and every monitor error set on a six-case problem."""
    c = Condition(n=6, truth_counts=(6, 0, 0, 0), n_local=1, n_inherited=2, n_monitor=2, overlap=1,
                  s_local=.7, s_inherited=.4, f=.1)
    # Case 0 local error, cases 1-2 inherited, 3-5 clean. One of 1-2 is shared, one other flips.
    for name in ("B_random", "D_local", "E_second", "F_pooled", "G_priority"):
        table, k, total, worlds = TABLES[name], 3, Fraction(0), 0
        for shared in (1, 2):
            for other in (0, 3, 4, 5):
                mon = {shared, other}
                cell = [2 * (i == 0) + ((i in {0, 1, 2}) != (i in mon)) for i in range(6)]
                perms, acc = 0, 0.0
                for order in itertools.permutations(range(6)):
                    sel = sorted(order, key=lambda i: -table[cell[i]])[:k]
                    acc += 3 - sum({0: .7, 1: .4, 2: .4}.get(i, -.1) for i in sel)
                    perms += 1
                total += Fraction(acc / perms)
                worlds += 1
        assert theory.exact_errors(c, name, k)["residual"] == pytest.approx(float(total / worlds), abs=1e-10)


CASES = [dict(overlap=h, n_monitor=nb, family=fam, pool=pool) for h, nb, fam, pool in
         [(0, 8, "prior", "all"), (3, 8, "current", "all"), (4, 4, "prior", "clean"), (2, 12, "omission", "all"),
          (3, 8, "mismatch", "all")]] + [dict(overlap=None), dict(overlap=0, n_local=0, n_inherited=0), dict(overlap=0, n_monitor=0)]


@pytest.mark.parametrize("change", CASES)
def test_simulation_agrees_with_exact_expectation(change):
    c, m = Condition(s_inherited=.6, f=.1, **change), 3000
    w = generate(c, 77, m)
    for p in (*TABLES, "oracle"):
        for k in (0, 4, 13, 40):
            r = evaluate(w, p, k, 77)["E"] / c.n
            se = max(r.std(ddof=1) / math.sqrt(m), 1e-9)
            assert abs(r.mean() - theory.exact_errors(c, p, k)["residual_risk"]) < 4.5 * se + 1e-9, (p, k)


def test_large_batch_formulas():
    """The three regimes stated in docs/MATHEMATICS.md."""
    cap = theory.captured
    # tight queue: the sign of the overlap effect is the sign of a - b
    assert cap(.2, .1, .08, .05) > cap(.2, .1, .02, .05)
    assert cap(.2, .2, .15, .05) == pytest.approx(cap(.2, .2, .04, .05))
    assert cap(.1, .2, .08, .05) < cap(.1, .2, .02, .05)
    # loose queue: overlap always hurts, with slope -(1-m)(1-k)/(1-m+2j)^2
    for a, b in ((.2, .1), (.2, .2), (.1, .2)):
        j, k, h = .05, .5, 1e-6
        slope = (cap(a, b, j + h, k) - cap(a, b, j - h, k)) / (2 * h)
        assert slope == pytest.approx(-(1 - a - b) * (1 - k) / (1 - a - b + 2 * j) ** 2, rel=1e-5)
    # harm threshold: exactly random there, worse above it, better below it
    a, b = .1, .2
    j = theory.harm_threshold(a, b)
    assert j < min(a, b)
    for k in (.05, .3, .8):
        assert cap(a, b, j, k) == pytest.approx(a * k)
        assert cap(a, b, j + .005, k) < a * k < cap(a, b, j - .005, k)
    assert theory.harm_threshold(.2, .1) > .1      # infeasible, so a better channel never harms


def test_finite_batches_approach_large_batch_formula():
    # one coherent mechanism only, so the second channel is the only signal
    c = Condition(n=4000, truth_counts=(1000,) * 4, n_local=0, n_inherited=800, n_monitor=400, overlap=300, pool="clean", **PERFECT)
    for k in (200, 1500):
        got = theory.exact_errors(c, "E_second", k)["corrected"] / 4000
        assert got == pytest.approx(theory.captured(.2, .1, .075, k / 4000), abs=1e-12)
