"""Event counts per batch and the metric dictionary built from them.

Every ratio pools numerators and denominators over batches. A zero denominator gives NaN.
"""
from __future__ import annotations

import numpy as np

COUNTS = ("N", "W", "K", "k", "E", "C", "HELD", "B", "I", "F", "H", "E0", "Z", "Q", "M",
          "TN", "J", "ALERT", "FALSE_ALERT", "W_local", "E0_local", "W_inherited", "E0_inherited")

# name: (numerator, denominator, range, meaning)
METRICS = {
    "residual_risk": (("E",), ("N",), (0, 1), "Released wrong statements per assigned case (primary)"),
    "initial_error_rate": (("W",), ("N",), (0, 1), "Wrong drafts per assigned case"),
    "escape_rate": (("E0",), ("W",), (0, 1), "Wrong drafts released still wrong"),
    "detection_rate": (("F",), ("W",), (0, 1), "Wrong drafts sent to review"),
    "prevention_rate": (("B",), ("W",), (0, 1), "Wrong drafts corrected or held"),
    "net_prevention": (("B", "-I"), ("N",), (-1, 1), "Errors stopped minus errors induced, per case"),
    "completion": (("C",), ("N",), (0, 1), "Correct released statements per assigned case"),
    "utilization": (("K",), ("k",), (0, 1), "Reviews used per review available"),
    "net_per_review": (("B", "-I"), ("K",), (-1, None), "Net errors removed per review"),
    "false_alert_rate": (("FALSE_ALERT",), ("ALERT",), (0, 1), "Alerts raised on correct drafts"),
    "unnecessary_review_rate": (("H",), ("K",), (0, 1), "Reviews spent on correct drafts"),
    "false_referral_rate": (("H",), ("N", "-W"), (0, 1), "Correct drafts sent to review"),
    "induced_error_rate": (("I",), ("N", "-W"), (0, 1), "Correct drafts made wrong by review"),
    "auto_acceptance": (("Q",), ("N",), (0, 1), "Released without review (coverage)"),
    "selective_risk": (("Z",), ("Q",), (0, 1), "Wrong among released without review"),
    "severe_rate": (("J",), ("N",), (0, 1), "Released misses of a truly new finding, per case"),
    "severe_given_new": (("J",), ("TN",), (0, 1), "Released misses among truly new findings"),
    "escape_local": (("E0_local",), ("W_local",), (0, 1), "Escape rate, internally inconsistent errors"),
    "escape_inherited": (("E0_inherited",), ("W_inherited",), (0, 1), "Escape rate, coherent errors"),
}


def count_events(truth, draft, mechanism, alert, reviewed, final, released, budget) -> dict:
    """Evaluator-side adjudication. Arrays are (batches, n); returns per-batch counts."""
    from .agents import INHERITED, LOCAL
    from .scenarios import NEW

    wrong0, wrong1 = draft != truth, final != truth
    s = lambda m: m.sum(axis=1).astype(int)
    b, n = truth.shape
    out = dict(
        N=np.full(b, n), W=s(wrong0), K=s(reviewed), k=np.full(b, min(budget, n)),
        E=s(released & wrong1), C=s(released & ~wrong1), HELD=s(~released),
        B=s(wrong0 & ~(released & wrong1)), I=s(~wrong0 & released & wrong1),
        F=s(wrong0 & reviewed), H=s(~wrong0 & reviewed), E0=s(wrong0 & released & wrong1),
        Z=s(released & ~reviewed & wrong1), Q=s(released & ~reviewed), M=s(~wrong0 & released & ~wrong1),
        TN=s(truth == NEW), J=s(released & (truth == NEW) & wrong1),
        ALERT=s(alert), FALSE_ALERT=s(alert & ~wrong0),
    )
    for name, code in (("local", LOCAL), ("inherited", INHERITED)):
        out["W_" + name] = s(mechanism == code)
        out["E0_" + name] = s((mechanism == code) & released & wrong1)
    check_conservation(out)
    return out


def check_conservation(c: dict) -> None:
    """Accounting identities that must hold in every batch, whatever the protocol."""
    ok = [
        (c["E"] == c["W"] - c["B"] + c["I"], "residual = initial - prevented + induced"),
        (c["C"] + c["E"] + c["HELD"] == c["N"], "every case has one terminal outcome"),
        (c["F"] + c["H"] == c["K"], "reviews split into wrong and correct drafts"),
        (c["E0"] + c["I"] == c["E"], "residual errors are original or induced"),
        (c["K"] <= c["k"], "review budget"),
        (c["E0"] == c["E0_local"] + c["E0_inherited"], "errors by mechanism"),
    ]
    for passed, name in ok:
        if not np.all(passed):
            raise AssertionError(f"conservation violated: {name}")
    if any(np.any(np.asarray(v) < 0) for v in c.values()):
        raise AssertionError("negative event count")


def _total(counts, terms, idx=None):
    total = 0
    for t in terms:
        sign, key = (-1, t[1:]) if t[0] == "-" else (1, t)
        total = total + sign * np.asarray(counts[key], dtype=float)
    return total if idx is None else total[idx]


def ratio(num: float, den: float) -> float:
    return float(num / den) if den else float("nan")


def metric(counts: dict, name: str) -> float:
    num, den, *_ = METRICS[name]
    return ratio(_total(counts, num).sum(), _total(counts, den).sum())


def summarize(counts: dict) -> dict:
    """All metrics plus mean counts per batch."""
    out = {name: metric(counts, name) for name in METRICS}
    out.update({f"mean_{k}": float(np.mean(counts[k])) if len(counts[k]) else float("nan") for k in COUNTS})
    out["batches"] = len(counts["N"])
    return out
