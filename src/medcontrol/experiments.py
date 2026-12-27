"""Configured experiments: calibration, the locked comparisons, the stress grid and pilots."""
from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__, theory
from .agents import AGENT_KINDS
from .evidence import dependence
from .metrics import summarize
from .reviewers import REVIEWERS
from .safety_gate import gate_panel, replay
from .scenarios import Condition
from .simulation import choose, evaluate, fit_benefit, generate, realized_dependence
from .statistics import (batches_needed, bootstrap_mean, bootstrap_metric, holm, paired_t, verdict,
                         zero_event_upper)

CORE = ("scenarios", "agents", "evidence", "reviewers", "oversight", "metrics", "simulation",
        "theory", "statistics", "safety_gate", "experiments")
ALL = ("A_none", "B_random", "C_rules", "D_local", "E_second", "F_pooled", "G_priority",
       "H_benefit", "H_benefit_cap", "G_shuffled", "oracle")
HEADLINE = ("risk", "net_per_review")


def sha(path) -> str:
    # Newlines are normalized so a Windows checkout gives the same digest.
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_config(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fingerprint(config_path) -> dict:
    here = Path(__file__).parent
    return {"config": sha(config_path), **{m: sha(here / f"{m}.py") for m in CORE}}


def base_condition(cfg, default_family, **changes) -> Condition:
    return Condition(**{**cfg["base"], "family": default_family, **changes})


def _tables(cond, cfg):
    """Protocol H fitted on development batches of the same condition."""
    dev = (cfg["seeds"]["development"], cfg["batches"]["development"])
    return {"H_benefit": fit_benefit(cond, *dev)[0], "H_benefit_cap": fit_benefit(cond, *dev, cap=True)[0]}


def _outcome(counts, outcome):
    if outcome == "risk":
        return counts["E"] / counts["N"]
    if outcome == "net_per_review":
        if np.any(counts["K"] == 0):
            raise ValueError("net_per_review needs at least one review in every batch")
        return (counts["B"] - counts["I"]) / counts["K"]
    raise ValueError(outcome)


def primary_effect(cfg, family, seed, batches):
    """Per-batch D and its parts, using the same cases at both overlap levels."""
    out = {}
    for level in ("low", "high"):
        c = base_condition(cfg, family, overlap=cfg[f"overlap_{level}"])
        w = generate(c, seed, batches)
        r = {p: evaluate(w, p, cfg["budget"], seed)["E"] / c.n for p in ("D_local", "G_priority")}
        out[f"G_{level}"] = r["D_local"] - r["G_priority"]
    out["D"] = out["G_low"] - out["G_high"]
    return out


def exact_primary(cfg, family):
    g = {}
    for level in ("low", "high"):
        c = base_condition(cfg, family, overlap=cfg[f"overlap_{level}"])
        r = {p: theory.exact_errors(c, p, cfg["budget"])["residual_risk"] for p in ("D_local", "G_priority")}
        g[f"G_{level}"] = r["D_local"] - r["G_priority"]
    return {**g, "D": g["G_low"] - g["G_high"]}


def calibrate(cfg) -> dict:
    """Batches for the locked set, from planning data only."""
    d = primary_effect(cfg, cfg["families"]["locked"], cfg["seeds"]["planning"], cfg["batches"]["planning"])["D"]
    sd, pr, b = float(d.std(ddof=1)), cfg["precision"], cfg["batches"]
    m = max(b["locked_minimum"], batches_needed(pr["sd_inflation"] * sd, pr["half_width"]))
    if m > b["locked_maximum"]:
        raise RuntimeError(f"{m} batches needed, above the locked maximum: redesign first")
    return dict(planning_batches=len(d), sd_D=sd, locked_batches=m)


def lock(config_path, lock_path) -> dict:
    cfg = load_config(config_path)
    record = dict(created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), version=__version__,
                  calibration=calibrate(cfg), fingerprint=fingerprint(config_path))
    Path(lock_path).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def verify_lock(config_path, lock_path) -> dict:
    record = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    now = fingerprint(config_path)
    changed = sorted(k for k in now if now[k] != record["fingerprint"].get(k))
    if changed:
        raise RuntimeError(f"locked files changed since the lock: {', '.join(changed)}")
    return record


def _arm(cfg, arm, seed, batches):
    cond = base_condition(cfg, cfg["families"]["locked"], **arm["cond"])
    tables = _tables(cond.but(family=cfg["families"]["development"], **arm.get("fit", {})), cfg) \
        if arm["protocol"].startswith("H_") else None
    w = generate(cond, seed, batches)
    counts = evaluate(w, arm["protocol"], arm["budget"], seed, tables)
    try:
        ex = theory.exact_errors(cond, arm["protocol"], arm["budget"], tables)
    except ValueError:
        ex = None
    return counts, ex, realized_dependence(w), cond


def run_locked(cfg, batches) -> pd.DataFrame:
    """Primary contrast, protocol family and extension family on the locked seed."""
    seed, boot, pr = cfg["seeds"]["locked"], cfg["seeds"]["bootstrap"], cfg["precision"]
    rows = []

    def add(cid, family, desc, diff, exact, sign, plus=float("nan"), minus=float("nan"), **extra):
        t = paired_t(diff)
        lo, hi = bootstrap_mean(diff, boot, pr["resamples"])
        rows.append(dict(id=cid, family=family, description=desc, estimate=t["mean"], boot_lo=lo, boot_hi=hi,
                         t_lo=t["lo"], t_hi=t["hi"], sd=t["sd"], se=t["se"], p=t["p"], batches=t["n"],
                         exact=exact, z_vs_exact=(t["mean"] - exact) / t["se"] if t["se"] and exact == exact else float("nan"),
                         mean_plus=plus, mean_minus=minus, predicted_sign=sign,
                         verdict=verdict(lo, hi, sign),
                         fragile=(verdict(lo, hi, sign) != verdict(t["lo"], t["hi"], sign)), **extra))

    ex = exact_primary(cfg, cfg["families"]["locked"])
    eff = primary_effect(cfg, cfg["families"]["locked"], seed, batches)
    add("P1", "primary", cfg["primary"]["description"], eff["D"], ex["D"], 1, eff["G_low"].mean(), eff["G_high"].mean())
    add("P1-low", "primary part", "G at low overlap", eff["G_low"], ex["G_low"], 1)
    add("P1-high", "primary part", "G at high overlap", eff["G_high"], ex["G_high"], 1)
    for fam in cfg["families"]["transfer"]:
        ex = exact_primary(cfg, fam)
        eff = primary_effect(cfg, fam, seed, batches)
        add(f"P1-{fam}", "transfer", f"Primary contrast, {fam} family", eff["D"], ex["D"], 1,
            eff["G_low"].mean(), eff["G_high"].mean())
    for family, items in cfg["comparisons"].items():
        for c in items:
            (cp, ep, dp, _), (cm, em, dm, _) = (_arm(cfg, c[s], seed, batches) for s in ("plus", "minus"))
            a, b = _outcome(cp, c["outcome"]), _outcome(cm, c["outcome"])
            key = lambda e, arm: e["residual_risk"] if c["outcome"] == "risk" else (e["corrected"] - e["induced"]) / e["reviews"]
            exact = key(ep, c["plus"]) - key(em, c["minus"]) if ep and em else float("nan")
            add(c["id"], family, c["description"], a - b, exact, c["predicted_sign"], a.mean(), b.mean(),
                joint_plus=dp["joint_error"], joint_minus=dm["joint_error"])
    df = pd.DataFrame(rows)
    df["p_holm"] = float("nan")
    for family in cfg["comparisons"]:
        m = df["family"] == family
        df.loc[m, "p_holm"] = holm(df.loc[m, "p"])
    return df


def run_locked_metrics(cfg, batches) -> pd.DataFrame:
    """Every metric for every protocol on the locked cases, with batch-bootstrap intervals."""
    seed, rows = cfg["seeds"]["locked"], []
    for level in ("low", "high"):
        cond = base_condition(cfg, cfg["families"]["locked"], overlap=cfg[f"overlap_{level}"])
        tables, w = _tables(cond.but(family=cfg["families"]["development"]), cfg), generate(cond, seed, batches)
        for p in ALL:
            counts = evaluate(w, p, cfg["budget"], seed, tables)
            s = summarize(counts)
            for name in ("residual_risk", "initial_error_rate", "escape_rate", "detection_rate", "prevention_rate",
                         "net_prevention", "completion", "utilization", "net_per_review", "false_alert_rate",
                         "unnecessary_review_rate", "false_referral_rate", "induced_error_rate", "auto_acceptance",
                         "selective_risk", "severe_rate", "severe_given_new", "escape_local", "escape_inherited"):
                lo, hi = bootstrap_metric(counts, name, cfg["seeds"]["bootstrap"], 1000)
                rows.append(dict(overlap=cond.overlap, protocol=p, metric=name, value=s[name], lo=lo, hi=hi,
                                 batches=batches))
    return pd.DataFrame(rows)


def _split(n, new):
    rest = n - new
    q = [rest // 3 + (i < rest % 3) for i in range(3)]
    return (q[0], new, q[1], q[2])


def grid_conditions(cfg):
    """Yield (panel, tag, condition, budgets, protocols, release rule, fit condition)."""
    g, k = cfg["grid"], cfg["budget"]
    B = lambda **c: base_condition(cfg, "prior", **c)
    main = ("B_random", "D_local", "E_second", "F_pooled", "G_priority", "H_benefit", "oracle")
    for h in g["overlaps"]:
        yield "budget_overlap", {}, B(overlap=h), g["budgets"], ALL, "release", None
        for nb in g["monitor_errors"]:
            yield "monitor_quality", {}, B(n_monitor=nb, overlap=h), [4, 8, 12, 16], main, "release", None
        for fam in ("prior", "current", "omission", "mismatch"):
            yield "family", {}, B(family=fam, overlap=h), [k], main, "release", None
        for ho in g["overlaps"]:
            yield "shift", dict(fit_overlap=ho), B(overlap=h), [k], ("D_local", "G_priority", "H_benefit"), "release", B(overlap=ho)
    for e in g["error_scale"]:
        for frac in (0.25, 0.75):
            yield "prevalence", dict(target_fraction=frac), B(n_local=e, n_inherited=e, overlap=round(frac * e)), [k], main, "release", None
    for h in (cfg["overlap_low"], cfg["overlap_high"]):
        for nl in g["local_counts"]:
            yield "local_errors", {}, B(n_local=nl, overlap=h), [k], main, "release", None
        for s in g["s"]:
            for f in g["f"]:
                yield "reviewer", {}, B(overlap=h, s_local=s, s_inherited=s, f=f), [k, 40], main + ("H_benefit_cap",), "release", None
        for name, change in REVIEWERS.items():
            yield "reviewer_dependence", dict(reviewer=name), B(overlap=h, **change), [4, k, 16], main, "release", None
        for new in g["new_cases"]:
            yield "new_findings", {}, B(overlap=h, truth_counts=_split(40, new)), [k], main, "release", None
        for rule in ("release", "hold_unreviewed_alerts", "hold_unreviewed"):
            yield "abstention", {}, B(overlap=h), g["budgets"], ("B_random", "D_local", "E_second", "F_pooled", "G_priority"), rule, None
    for w in g["monitor_weights"]:
        for place in ("random", "selective"):
            yield "placement", {}, B(overlap=None, placement=place, monitor_weight=w), [4, k, 16], main, "release", None
    for name, change in AGENT_KINDS.items():
        yield "agent_kind", dict(agent=name), B(**{"monitor_weight": 1.0, **change}), [k], main, "release", None
    perfect = REVIEWERS["perfect"]
    for name, c, budgets in (
            ("no_agent_errors", B(n_local=0, n_inherited=0, overlap=0), [k]),
            ("perfect_monitor", B(n_monitor=0, overlap=0), [k]),
            ("zero_review", B(), [0]),
            ("full_perfect_review", B(**perfect), [40]),
            ("perfect_review", B(**perfect), [k]),
            ("independent_channel", B(overlap=None), [k])):
        yield "control", dict(control=name), c, budgets, ALL, "release", None


def run_grid(cfg, batches=None) -> pd.DataFrame:
    """Stress grid. Every cell reports the simulated value and, where it exists, the exact one."""
    seed, m, rows = cfg["seeds"]["stress"], batches or cfg["batches"]["stress"], []
    cache: dict = {}
    for panel, tag, cond, budgets, protocols, rule, fit in grid_conditions(cfg):
        if cond not in cache:
            w = generate(cond, seed, m)
            cache = {cond: (w, realized_dependence(w))}   # keep one world: memory stays flat
        w, dep = cache[cond]
        tables = _tables(fit or cond, cfg)
        for k in budgets:
            for p in protocols:
                counts = evaluate(w, p, k, seed, tables, rule)
                risk = counts["E"] / counts["N"]
                exact = float("nan")
                if rule == "release" and p != "G_shuffled":
                    try:
                        exact = theory.exact_errors(cond, p, k, tables)["residual_risk"]
                    except ValueError:
                        pass
                se = float(risk.std(ddof=1) / math.sqrt(m))
                c = cond.to_dict()
                c["truth_counts"] = "/".join(map(str, c["truth_counts"]))
                rows.append(dict(panel=panel, **tag, protocol=p, budget=k, release_rule=rule, **c, **dep,
                                 risk_se=se, exact_risk=exact, **summarize(counts)))
    df = pd.DataFrame(rows)
    zero = (df["mean_E"] == 0)
    df["zero_event_upper"] = np.where(zero, zero_event_upper(m), np.nan)
    return df


def corrected_pilot(cfg) -> dict:
    """The original fixture (confounded) next to one with both marginals fixed, both exact."""
    out = {}
    perfect = dict(s_local=1.0, s_inherited=1.0, f=0.0, pool="clean", family="prior")
    designs = {
        "original_confounded": {"separate": dict(n_monitor=4, overlap=0), "shared": dict(n_monitor=8, overlap=4)},
        "corrected_matched": {f"overlap_{h}": dict(n_monitor=8, overlap=h) for h in range(5)},
    }
    names = {"random": "B_random", "summary": "D_local", "source": "E_second", "union": "F_pooled", "priority": "G_priority"}
    for design, worlds in designs.items():
        for world, change in worlds.items():
            c = base_condition(cfg, "prior", **{**perfect, **change})
            dep = dependence(8 / 40, c.n_monitor / 40, c.overlap / 40)
            out.setdefault(design, {})[world] = dict(
                dependence={k: (None if v != v else v) for k, v in dep.items()},
                expected_wrong_releases={f"k={k}": {n: theory.exact_errors(c, p, k)["residual"] for n, p in names.items()}
                                         for k in (4, 8)})
    return out


def run_gate(cfg) -> pd.DataFrame:
    rows = []
    for rate in cfg["grid"]["missing_rates"]:
        for gated in (False, True):
            r = gate_panel(cfg["seeds"]["stress"], cfg["batches"]["gate"], missing_rate=rate, gated=gated)
            r["reasons"] = json.dumps(r["reasons"], sort_keys=True)
            rows.append(dict(missing_rate=rate, gate=gated, **r))
    return pd.DataFrame(rows)


def example_traces(cfg) -> list:
    """Case-level traces for one development batch at low and high overlap."""
    seed, out = cfg["seeds"]["development"], []
    for h in (cfg["overlap_low"], cfg["overlap_high"]):
        w = generate(base_condition(cfg, "prior", overlap=h), seed, 1)
        for p in ("B_random", "D_local", "E_second", "F_pooled", "G_priority"):
            for t in replay(w, choose(w, p, cfg["budget"], seed)):
                out.append(dict(overlap=h, protocol=p, budget=cfg["budget"], **t))
    return out


def environment() -> dict:
    def version(p):
        try:
            return metadata.version(p)
        except metadata.PackageNotFoundError:
            return None
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                cwd=Path(__file__).parent).stdout.strip() or None
    except OSError:
        commit = None
    return dict(python=sys.version.split()[0], os=platform.platform(), machine=platform.machine(),
                medcontrol=__version__, commit=commit,
                packages={p: version(p) for p in ("numpy", "scipy", "pandas", "matplotlib")})
