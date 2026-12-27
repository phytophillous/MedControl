"""Descriptive metrics for a single endpoint, with explicit missing estimates."""
import math
from collections.abc import Sequence

import numpy as np
from scipy.special import entr
from scipy.stats import rankdata

from ..core.schemas import Prediction
from ..evidence import dependence

Rows = Sequence[Prediction]


def _ratio(a: int, b: int) -> float | None:
    return float(a / b) if b else None


def _binary(y: np.ndarray, pred: np.ndarray, score: np.ndarray | None) -> dict:
    positives, negatives = int(y.sum()), int((~y).sum())
    tp, tn = int((y & pred).sum()), int((~y & ~pred).sum())
    recall, specificity = _ratio(tp, positives), _ratio(tn, negatives)
    both = positives and negatives
    auc = ap = None
    if both and score is not None:
        auc = float((rankdata(score)[y].sum() - positives*(positives+1)/2) /
                    (positives*negatives))
        order = np.argsort(-score)
        ends = np.flatnonzero(np.r_[np.diff(score[order]) != 0, True])
        hits = np.cumsum(y[order])[ends]
        ap = float(np.sum(np.diff(np.r_[0, hits]) * hits / (ends+1)) / positives)
    return dict(positive=positives, negative=negatives, sensitivity=recall, recall=recall,
                specificity=specificity, precision=_ratio(tp, int(pred.sum())),
                f1=_ratio(2*tp, positives + int(pred.sum())),
                balanced_accuracy=(recall + specificity)/2 if both else None,
                auroc=auc, auprc=ap)


def _calibration(p: np.ndarray, y: np.ndarray, bins: int) -> tuple[list, float]:
    group = np.minimum((p*bins).astype(int), bins-1)
    counts, estimates, observed = (np.bincount(group, weights=w) for w in (None, p, y))
    curve = [dict(bin=int(i), count=int(counts[i]), predicted=float(estimates[i]/counts[i]),
                  observed=float(observed[i]/counts[i])) for i in np.flatnonzero(counts)]
    return curve, float(abs(estimates-observed).sum()/len(p))


def _selective(errors: np.ndarray, confidence: np.ndarray) -> tuple[list, float]:
    order = np.argsort(-confidence)
    ends = np.flatnonzero(np.r_[np.diff(confidence[order]) != 0, True])
    risk = np.cumsum(errors[order])[ends] / (ends+1)
    coverage = (ends+1)/len(order)
    curve = [dict(coverage=float(c), selective_risk=float(r)) for c, r in zip(coverage, risk)]
    return curve, float(np.diff(np.r_[0, coverage]) @ risk)


def distribution(row: Prediction) -> tuple[float, ...] | None:
    if row.probability is not None:
        return (1-row.probability, row.probability)
    return row.probabilities


def _mean(values: list) -> float | None:
    return float(np.mean(values)) if values and None not in values else None


def classify(rows: Rows, bins: int = 10) -> dict:
    """Summarize one validated model and endpoint. Never impute a missing reference."""
    if type(bins) is not int or not 1 <= bins <= 10000 or not rows:
        raise ValueError("need records and an integer bin count in 1..10000")
    k = rows[0].n_classes
    known = [r for r in rows if r.reference_label is not None]
    y = np.array([r.reference_label for r in known], dtype=int)
    pred = np.array([r.prediction for r in known], dtype=int)
    errors = pred != y
    probs = [distribution(r) for r in rows]
    p = np.array(probs) if None not in probs else None
    result = dict(total=len(rows), labeled=len(y), error_rate=_ratio(errors.sum(), len(y)),
                  mean_external_uncertainty=_mean([r.uncertainty for r in rows]),
                  mean_confidence_uncertainty=_mean([1-r.confidence if r.confidence is not None
                                                     else None for r in rows]),
                  mean_entropy=float(entr(p).sum(axis=1).mean()) if p is not None else None,
                  brier_score=None, ece=None, calibration_curve=None, aurc=None, risk_coverage=None)
    labeled = [distribution(r) for r in known]
    q = np.array(labeled) if known and None not in labeled else None
    if k == 2:
        score = q[:, 1] if q is not None else None
        if known and all(r.logit is not None for r in known):
            score = np.array([r.logit for r in known])
        result.update(_binary(y == 1, pred == 1, score))
    else:
        classes = {str(c): _binary(y == c, pred == c, q[:, c] if q is not None else None)
                   for c in range(k)}
        result.update(by_class=classes, balanced_accuracy=_mean([v["recall"] for v in classes.values()]))
    if q is not None:
        loss = np.square(q - (y[:, None] == np.arange(k))).sum(axis=1)
        result["brier_score"] = float(loss.mean() / (2 if k == 2 else 1))
        forecast = q[:, 1] if k == 2 else q[np.arange(len(y)), pred]
        target = y if k == 2 else ~errors
        result["calibration_curve"], result["ece"] = _calibration(forecast, target, bins)
    confidence = None
    if known and all(r.confidence is not None for r in known):
        confidence = np.array([r.confidence for r in known])
    elif q is not None:
        confidence = q[np.arange(len(y)), pred]
    if confidence is not None:
        result["risk_coverage"], result["aurc"] = _selective(errors, confidence)
    return result


def compare(first: Rows, second: Rows) -> dict:
    """Pair by case within one validated endpoint, retaining paired denominators."""
    lookup = {r.case_id: r for r in second}
    matched = [(r, lookup[r.case_id]) for r in first if r.case_id in lookup]
    pairs = [(r, s) for r, s in matched if None not in (r.reference_label, s.reference_label)]
    n = len(pairs)
    a = np.array([r.prediction != r.reference_label for r, _ in pairs], dtype=bool)
    b = np.array([s.prediction != s.reference_label for _, s in pairs], dtype=bool)
    dep = dependence(float(a.mean()), float(b.mean()), float((a & b).mean())) if n else {}
    names = ("agent_error", "monitor_error", "joint_error", "phi", "jaccard",
             "p_monitor_given_agent", "p_agent_given_monitor")
    aliases = dict(phi="error_correlation", jaccard="error_overlap")
    result = {aliases.get(k,k): float(dep[k]) if n and math.isfinite(dep[k]) else None for k in names}
    return dict(result, matched=len(matched), labeled=n,
                disagreement=_ratio(sum(r.prediction != s.prediction for r,s in matched), len(matched)),
                same_wrong_answer=_ratio(sum(r.prediction == s.prediction != r.reference_label
                                             for r,s in pairs), n))
