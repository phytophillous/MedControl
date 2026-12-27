"""Compare aligned reference and target windows. No causal attribution."""
from collections.abc import Sequence

import numpy as np
from scipy.stats import wasserstein_distance


def _vector(values: Sequence[float]) -> np.ndarray:
    x = np.asarray(values, float)
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all():
        raise ValueError("expected finite nonempty vector")
    return x


def shift(reference: Sequence[float], target: Sequence[float], cuts: Sequence[float]) -> dict:
    """Numeric feature shift with predetermined interior bin boundaries."""
    a, b, edges = map(_vector, (reference, target, cuts))
    if not (np.diff(edges)>0).all():
        raise ValueError("cuts must increase")
    def density(x):
        counts = np.histogram(x, np.r_[-np.inf, edges, np.inf])[0]
        p = np.maximum(counts/len(x), 1e-6)
        return p/p.sum()
    p, q = density(a), density(b)
    return dict(wasserstein=float(wasserstein_distance(a,b)), psi=float(((q-p)*np.log(q/p)).sum()))


def drift(reference: dict, target: dict) -> dict:
    """Differences between comparable SDK metric dictionaries."""
    return {k: target[k]-reference[k] if None not in (reference.get(k), target.get(k)) else None
            for k in ("ece", "brier_score", "error_rate", "auroc", "error_overlap", "joint_error")}


def detection(scores: Sequence[float], change: int, threshold: float) -> dict:
    """Evaluate alarms against a known simulated change index."""
    values = _vector(scores)
    if type(change) is not int or not 0 < change < len(values) or not np.isfinite(threshold):
        raise ValueError("need a known change between observed windows and finite threshold")
    alarms = values >= threshold
    hits = np.flatnonzero(alarms[change:])
    return dict(false_alarm_rate=float(alarms[:change].mean()), delay=int(hits[0]) if hits.size else None)
