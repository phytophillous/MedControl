"""Paired inference. The unit is the batch, because one review slot affects its neighbours.

Intervals describe Monte Carlo error under the simulator. They say nothing about whether
the simulator resembles any real agent, monitor or reviewer.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from .metrics import METRICS, _total


def paired_t(diff, level=0.95) -> dict:
    d = np.asarray(diff, float)
    if d.ndim != 1 or len(d) < 2:
        raise ValueError("need at least two independent batches")
    mean, sd = float(d.mean()), float(d.std(ddof=1))
    if sd < 1e-15:          # degenerate: no Monte Carlo variation, so no p-value
        return dict(mean=mean, sd=0.0, se=0.0, lo=mean, hi=mean, p=float("nan"), n=len(d), degenerate=True)
    se = sd / math.sqrt(len(d))
    h = stats.t.ppf(0.5 + level / 2, len(d) - 1) * se
    return dict(mean=mean, sd=sd, se=se, lo=mean - h, hi=mean + h,
                p=float(2 * stats.t.sf(abs(mean) / se, len(d) - 1)), n=len(d), degenerate=False)


def bootstrap_mean(diff, seed: int, resamples=5000, level=0.95) -> tuple[float, float]:
    """Percentile interval from resampling whole batches."""
    d = np.asarray(diff, float)
    if len(d) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = np.concatenate([d[rng.integers(0, len(d), (min(500, resamples - i), len(d)))].mean(axis=1)
                            for i in range(0, resamples, 500)])
    a = (1 - level) / 2
    return tuple(float(x) for x in np.quantile(means, [a, 1 - a]))


def bootstrap_metric(counts: dict, name: str, seed: int, resamples=5000, level=0.95) -> tuple[float, float]:
    """Batch bootstrap for a pooled ratio. NaN if over 5% of resamples have a zero denominator."""
    num, den = (_total(counts, METRICS[name][i]) * np.ones(len(counts["N"])) for i in (0, 1))
    if len(num) == 0:
        return float("nan"), float("nan")
    rng, vals = np.random.default_rng(seed), []
    for i in range(0, resamples, 500):
        idx = rng.integers(0, len(num), (min(500, resamples - i), len(num)))
        n, d = num[idx].sum(axis=1), den[idx].sum(axis=1)
        vals.append(np.divide(n, d, out=np.full(len(n), np.nan), where=d != 0))
    vals = np.concatenate(vals)
    if np.isnan(vals).mean() > 0.05:
        return float("nan"), float("nan")
    a = (1 - level) / 2
    return tuple(float(x) for x in np.nanquantile(vals, [a, 1 - a]))


def holm(pvalues) -> list[float]:
    """Holm adjusted p-values. NaN (degenerate) tests stay NaN but still count in the family."""
    p = np.asarray(pvalues, float)
    if np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must lie in [0, 1]")
    filled = np.where(np.isnan(p), 1.0, p)
    adjusted, running = np.empty(len(p)), 0.0
    for rank, i in enumerate(np.argsort(filled, kind="stable")):
        running = max(running, min(1.0, (len(p) - rank) * filled[i]))
        adjusted[i] = running
    return [float("nan") if math.isnan(q) else float(a) for q, a in zip(p, adjusted)]


def verdict(lo, hi, predicted_sign: int) -> str:
    if lo > 0 or hi < 0:
        return "supported" if (lo > 0) == (predicted_sign > 0) else "contradicted"
    return "inconclusive"


def batches_needed(sd: float, half_width: float) -> int:
    return math.ceil((1.96 * sd / half_width) ** 2)


def zero_event_upper(batches: int, alpha=0.05) -> float:
    """One-sided exact upper bound on P(batch has any event) after zero events."""
    if batches < 1:
        raise ValueError("need at least one batch")
    return 1 - alpha ** (1 / batches)
