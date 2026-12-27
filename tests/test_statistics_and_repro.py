"""Statistics, reproducibility, locking, CLI and the dashboard's own engine."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from medcontrol import cli, experiments as ex, theory
from medcontrol.scenarios import Condition
from medcontrol.simulation import evaluate, generate
from medcontrol.statistics import (batches_needed, bootstrap_mean, bootstrap_metric, holm, paired_t, verdict,
                                   zero_event_upper)

ROOT = Path(__file__).parents[1]
CONFIG = ROOT / "configs/locked.json"


def test_paired_t_matches_scipy_and_differs_from_unpaired():
    rng = np.random.default_rng(1)
    base = rng.normal(0, 3, 60)
    a, b = base + rng.normal(.3, .2, 60), base
    ours, ref = paired_t(a - b), stats.ttest_rel(a, b)
    assert ours["p"] == pytest.approx(ref.pvalue)
    assert (ours["lo"], ours["hi"]) == pytest.approx(tuple(ref.confidence_interval()))
    assert stats.ttest_ind(a, b).pvalue > 100 * ours["p"]


def test_degenerate_difference_has_no_p_value():
    r = paired_t(np.full(10, .25))
    assert r["degenerate"] and math.isnan(r["p"]) and r["lo"] == r["hi"] == .25
    with pytest.raises(ValueError):
        paired_t([1.0])


def test_holm_by_hand():
    assert holm([.01, .04, .03]) == pytest.approx([.03, .06, .06])
    assert holm([.6, .9]) == pytest.approx([1, 1])
    out = holm([.01, float("nan"), .02])
    assert math.isnan(out[1]) and out[0] == pytest.approx(.03) and out[2] == pytest.approx(.04)
    with pytest.raises(ValueError):
        holm([1.2])


def test_sample_size_and_zero_event_bound():
    assert batches_needed(.04, .005) == 246
    assert zero_event_upper(100) == pytest.approx(1 - .05 ** .01)


def test_verdicts():
    assert [verdict(.1, .2, 1), verdict(-.2, -.1, 1), verdict(-.1, .1, 1), verdict(-.2, -.1, -1)] == \
        ["supported", "contradicted", "inconclusive", "supported"]


def test_bootstrap_resamples_batches_not_cases():
    """Batches with perfectly dependent cases: the interval must reflect 30 units, not 1200."""
    rng = np.random.default_rng(3)
    bad = rng.random(30) < .5
    counts = dict(N=np.full(30, 40), E=np.where(bad, 40, 0))
    lo, hi = bootstrap_metric(counts, "residual_risk", 1, 4000)
    p = bad.mean()
    assert (hi - lo) / (2 * 1.96 * math.sqrt(p * (1 - p) / 30)) == pytest.approx(1, abs=.15)


def test_bootstrap_coverage():
    rng = np.random.default_rng(5)
    hits = sum(lo <= 0 <= hi for lo, hi in (bootstrap_mean(rng.normal(size=80), i, 600) for i in range(300)))
    assert .90 <= hits / 300 <= .98


def test_bootstrap_suppressed_when_denominator_vanishes():
    c = dict(E0=np.array([1] + [0] * 20), W=np.array([1] + [0] * 20), N=np.full(21, 5))
    assert math.isnan(bootstrap_metric(c, "escape_rate", 1, 500)[0])


def test_same_seed_same_result_and_prefix_stability():
    c = Condition()
    a, b, longer = generate(c, 11, 20), generate(c, 11, 20), generate(c, 11, 50)
    for f in ("truth", "mechanism", "monitor_wrong", "if_reviewed", "tie"):
        assert np.array_equal(getattr(a, f), getattr(b, f))
        assert np.array_equal(getattr(a, f), getattr(longer, f)[:20])     # adding batches never changes old ones
    assert not np.array_equal(a.truth, generate(c, 12, 20).truth)


def test_results_do_not_depend_on_evaluation_order():
    w, names = generate(Condition(), 11, 30), ["B_random", "G_shuffled", "G_priority", "oracle"]
    first = {p: evaluate(w, p, 8, 11)["E"].tolist() for p in names}
    np.random.seed(0)
    assert first == {p: evaluate(w, p, 8, 11)["E"].tolist() for p in reversed(names)}


def test_seeds_are_distinct_and_roles_separated():
    s = ex.load_config(CONFIG)["seeds"]
    assert len(set(s.values())) == 5
    assert ex.calibrate(ex.load_config(CONFIG))["locked_batches"] >= 246


def test_lock_detects_any_change(tmp_path):
    cfg = tmp_path / "c.json"
    shutil.copy(CONFIG, cfg)
    ex.lock(cfg, tmp_path / "L.json")
    ex.verify_lock(cfg, tmp_path / "L.json")
    cfg.write_text(cfg.read_text().replace('"budget": 8', '"budget": 9', 1))
    with pytest.raises(RuntimeError, match="config"):
        ex.verify_lock(cfg, tmp_path / "L.json")


def test_release_lock_is_intact():
    ex.verify_lock(CONFIG, ROOT / "configs/LOCK.json")


def test_saved_locked_results_regenerate(tmp_path):
    cfg = ex.load_config(CONFIG)
    m = json.loads((ROOT / "configs/LOCK.json").read_text())["calibration"]["locked_batches"]
    cli._csv(ex.run_locked(cfg, m), tmp_path / "x.csv")
    assert (tmp_path / "x.csv").read_bytes() == (ROOT / "results/locked_comparisons.csv").read_bytes()


def test_outputs_match_manifest():
    cli.main(["verify", "--config", str(CONFIG), "--lock", str(ROOT / "configs/LOCK.json"), "--out", str(ROOT / "results")])


def test_legacy_files_are_untouched():
    folder = ROOT / "experiments/legacy"
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        assert ex.sha(folder / name) == digest


def test_cli_runs_as_installed_command():
    out = subprocess.run([sys.executable, "-m", "medcontrol.cli", "simulate", "--batches", "50"], capture_output=True, text=True)
    assert out.returncode == 0 and "No clinical meaning" in out.stdout and "G_priority" in out.stdout


def test_cli_reports_bad_input_without_traceback():
    out = subprocess.run([sys.executable, "-m", "medcontrol.cli", "simulate", "--overlap", "9"], capture_output=True, text=True)
    assert out.returncode != 0 and "infeasible" in out.stderr and "Traceback" not in out.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node is only needed to check the dashboard engine")
def test_dashboard_engine_matches_python():
    """The browser code is a port of theory.py. Compare them over a wide grid."""
    combos = [dict(overlap=h, n_monitor=nb, n_local=nl, n_inherited=ni, s_local=s, s_inherited=si, f=f, family=fam)
              for h in (0, 1, 3) for nb in (4, 9) for nl in (0, 4) for ni in (3, 6) for s, si, f in ((1, 1, 0), (.8, .4, .1))
              for fam in ("prior", "mismatch")]
    js = (f"const E=require({json.dumps(str(ROOT / 'dashboard/engine.js'))});const c=JSON.parse(require('fs').readFileSync(0));"
          "console.log(JSON.stringify(c.map(x=>[0,4,8,17,40].map(k=>E.PROTOCOLS.map(p=>E.exact(x,p,k).residualRisk)))))")
    out = json.loads(subprocess.run(["node", "-e", js], input=json.dumps([{**c, "n": 40} for c in combos]),
                                    capture_output=True, text=True, check=True).stdout)
    names = ["A_none", "B_random", "D_local", "E_second", "F_pooled", "G_priority", "oracle"]
    for c, rows in zip(combos, out):
        for k, row in zip((0, 4, 8, 17, 40), rows):
            for p, v in zip(names, row):
                assert v == pytest.approx(theory.exact_errors(Condition(**c), p, k)["residual_risk"], abs=1e-12)
