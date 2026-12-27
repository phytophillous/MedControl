"""Second evidence channel and the dependence between its errors and the agent's."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .agents import INHERITED, LOCAL
from .scenarios import FAMILIES, Condition, smallest, stream


@dataclass(frozen=True)
class PublicView:
    """Everything a monitoring policy may see. No truth, mechanism or reviewer outcome."""

    draft: np.ndarray
    summary: np.ndarray
    second: np.ndarray

    def signals(self):
        """Local contradiction L and second-channel disagreement V."""
        return self.draft != self.summary, self.draft != self.second


def draw_second_channel(cond: Condition, seed: int, truth: np.ndarray, mechanism: np.ndarray):
    """Return (second reading, monitor error mask); every batch has exactly n_monitor errors.

    Shared random keys make the error sets nested across overlap levels, so paired
    conditions change only the dependence structure.
    """
    _, mask = FAMILIES[cond.family]
    inherited = mechanism == INHERITED
    blocked = 10.0 * ((truth & 1) == 0) if cond.family == "omission" else 0.0
    if cond.overlap is None:
        # Exponential keys: weighted sampling without replacement over all eligible cases.
        weight = np.where((truth & 2) > 0, cond.monitor_weight, 1.0)
        key = -np.log1p(-stream(seed, "monitor").random(truth.shape)) / weight
        wrong = smallest(key + 1e6 * (np.asarray(blocked) > 0), cond.n_monitor)
    else:
        shared = smallest(stream(seed, "shared").random(truth.shape) + 10.0 * ~inherited, cond.overlap)
        excluded = inherited | (mechanism == LOCAL) if cond.pool == "clean" else inherited
        key = stream(seed, "monitor").random(truth.shape) + 10.0 * excluded + blocked
        wrong = shared | smallest(key, cond.n_monitor - cond.overlap)
    return np.where(wrong, truth ^ mask, truth).astype(np.int8), wrong


def frechet_bounds(a: float, b: float) -> tuple[float, float]:
    """Feasible range of the joint error probability for marginals a and b."""
    _check_prob(a, b)
    return max(0.0, a + b - 1.0), min(a, b)


def joint_table(a: float, b: float, joint: float) -> np.ndarray:
    """2x2 error table [[neither, monitor only], [agent only, both]] with exact marginals."""
    lo, hi = frechet_bounds(a, b)
    if not lo - 1e-12 <= joint <= hi + 1e-12:
        raise ValueError(f"joint error {joint} outside feasible range [{lo}, {hi}]")
    return np.array([[1 - a - b + joint, b - joint], [a - joint, joint]])


def joint_from_phi(a: float, b: float, phi: float) -> float:
    if a in (0, 1) or b in (0, 1):
        raise ValueError("phi is undefined when a marginal is 0 or 1")
    joint = a * b + phi * np.sqrt(a * (1 - a) * b * (1 - b))
    joint_table(a, b, joint)
    return float(joint)


def dependence(a: float, b: float, joint: float) -> dict:
    """Dependence measures. Undefined quantities are NaN, never silently zero."""
    joint_table(a, b, joint)
    nan, sd = float("nan"), np.sqrt(a * (1 - a) * b * (1 - b))
    union = a + b - joint
    return dict(agent_error=a, monitor_error=b, joint_error=joint,
                p_monitor_given_agent=joint / a if a else nan,
                p_agent_given_monitor=joint / b if b else nan,
                phi=(joint - a * b) / sd if sd > 0 else nan,
                jaccard=joint / union if union else nan)


def _check_prob(*ps):
    if not all(0 <= p <= 1 for p in ps):
        raise ValueError("probabilities must lie in [0, 1]")
