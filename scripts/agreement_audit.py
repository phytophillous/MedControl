"""Exploratory: spend part of the review budget on a random audit of model agreements.

Added after the locked real-case study, on test results that were already known. It was not
pre-specified. It reads the locked files and changes none of them.

If review goes only to disagreements, nobody sees the cases where the agent and the monitor
give the same wrong answer. Here ``n`` of the budgeted reviews go to a simple random sample of
the agreements, and the rest follow the learned order. Two things are reported:

* how precisely the audit estimates the share of agreements that are wrong
* what it costs in expected wrong releases, because fewer disagreements are reviewed

Run from the repository root: ``python scripts/agreement_audit.py``
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from medcontrol import realcases as rc
from medcontrol.oversight import expected_gain

SHARES = (0, 0.1, 0.2, 0.35, 0.5)  # of the review budget
AGREE = [0, 2]  # alert patterns where the draft equals the monitor's reading


def margin(p: float, n: int, population: int, z: float = 1.959964) -> float:
    """Half-width of the normal 95% interval for a simple random sample without replacement."""
    if n == 0:
        return float("nan")
    return z * np.sqrt(p * (1 - p) / n * (population - n) / (population - 1))


def audit_risk(size, wrong, table, budget, n, s, f) -> float:
    """Expected wrong releases / all cases with ``n`` reviews moved to random agreements."""
    size, wrong = np.asarray(size, float), np.asarray(wrong, float)
    total, agree = size.sum(), size[AGREE].sum()
    rest = budget - n / total
    if not 0 <= n <= agree or rest < 0:
        raise ValueError("the audit does not fit the budget or the number of agreements")
    if n and (rc.review_share(size, table, rest)[AGREE] > 0).any():
        raise ValueError("the main queue also reaches agreements, so the two samples would overlap")
    p = wrong[AGREE].sum() / agree
    return float(rc.risk(size, wrong, table, rest, s, f) - n * expected_gain(p, s, f) / total)


def study(root=".") -> pd.DataFrame:
    rc.verify_real(root)
    cfg = json.loads((Path(root) / "configs/real.json").read_text(encoding="utf-8"))
    dev, test = rc.load("development", root), rc.load("test", root)
    agent, monitors, budget = cfg["agent"], cfg["monitors"], cfg["budget"]
    s, f = cfg["reviewer"]["s"], cfg["reviewer"]["f"]
    cut = rc.thresholds(dev, [agent, *monitors])
    rd, rt = (rc.readings(d, cut, agent, monitors) for d in (dev, test))
    bad = rt["draft"] != rt["truth"]
    rows = []
    for m in monitors:
        cell = rc.cells(rt, m)
        size, wrong = np.bincount(cell, minlength=4), np.bincount(cell, weights=bad, minlength=4)
        table = rc.fit_order(rc.cells(rd, m), rd["draft"] != rd["truth"], s, f)
        agreements, hidden = int(size[AGREE].sum()), int(wrong[AGREE].sum())
        for share in SHARES:
            n = round(share * budget * len(test))
            rows.append(dict(monitor=m, patients=len(test), budget_reviews=budget * len(test), audit_reviews=n,
                             agreements=agreements, wrong_agreements=hidden, hidden_error_rate=hidden / agreements,
                             margin_95=margin(hidden / agreements, n, agreements),
                             wrong_release_rate=audit_risk(size, wrong, table, budget, n, s, f)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Exploratory audit of model agreements")
    parser.add_argument("--out", default="results/exploratory/agreement_audit.csv")
    out = Path(parser.parse_args().out)
    result = study()
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False, float_format="%.10g", lineterminator="\n")
    print(result.to_string(index=False))
