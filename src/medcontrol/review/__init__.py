"""Offline queues with no test reference in the routing interface."""
import math
import random
from collections import defaultdict
from dataclasses import dataclass
from time import perf_counter
from typing import Literal, Self

import numpy as np
from pydantic import Field, model_validator

from ..core.schemas import Label, Name, Record
from ..oversight import expected_gain


@dataclass(frozen=True)
class Case:
    key: str
    prediction: int
    monitor: int
    uncertainty: float
    severity: float = 1
    cost: float = 1
    shift: float = 0

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key.strip():
            raise ValueError("case key required")
        if any(type(x) is not int or x < 0 for x in (self.prediction, self.monitor)):
            raise ValueError("expected class indices")
        if not all(math.isfinite(x) for x in (self.cost, self.severity, self.shift, self.uncertainty)):
            raise ValueError("nonfinite case attributes")
        if self.cost <= 0 or self.severity < 0 or not 0 <= self.uncertainty <= 1 or not 0 <= self.shift <= 1:
            raise ValueError("invalid cost, severity, uncertainty or shift")

    @property
    def cell(self) -> tuple[bool, bool]:
        return self.prediction != self.monitor, self.uncertainty >= .5


class Feedback(Record):
    key: Name
    action: Literal["accept", "correct", "reject"]
    reason: Name | None = None
    correction: Label | None = None
    duration_s: float = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (self.action == "correct") != (self.correction is not None):
            raise ValueError("provide a replacement only for a correction")
        if self.action == "correct" and self.reason is None:
            raise ValueError("corrections require a reason")
        return self


@dataclass(frozen=True)
class History:
    keys: frozenset[str]
    rates: dict[tuple[bool, bool], tuple[float, float]]


def _check(cases: list[Case], references: dict[str, int]) -> None:
    if not cases or len({c.key for c in cases}) != len(cases):
        raise ValueError("expected unique nonempty panel")
    if any(type(references.get(c.key)) is not int or references[c.key] < 0 for c in cases):
        raise ValueError("complete integer references required")


def fit(cases: list[Case], references: dict[str, int]) -> History:
    """Development-only estimates per disagreement and uncertainty cell."""
    _check(cases, references)
    cells = defaultdict(list)
    for c in cases:
        y = references[c.key]
        cells[c.cell].append((c.prediction != y, c.prediction != y and c.monitor != y))
    rates = {k: tuple((np.sum(v, axis=0)+1)/(len(v)+2)) for k,v in cells.items()}
    return History(frozenset(c.key for c in cases), rates)


@dataclass(frozen=True)
class Assignment:
    key: str
    reviewer: int
    priority: float
    components: dict[str, float]


POLICIES = ("none", "first", "random", "uncertainty", "disagreement",
            "severity", "correlation", "hybrid", "learned")


def allocate(cases: list[Case], policy: str, budget: float, *, seed: int = 0,
             capacities: list[int] | None = None, history: History | None = None,
             weights: dict[str, float] | None = None, per_cost: bool = False) -> list[Assignment]:
    """Greedy, auditable ranking. Budget is in cost units and capacity in cases."""
    if policy not in POLICIES or not math.isfinite(budget) or budget < 0:
        raise ValueError("invalid policy or budget")
    if len(set(c.key for c in cases)) != len(cases):
        raise ValueError("duplicate key")
    slots = [len(cases)] if capacities is None else list(capacities)
    if any(type(s) is not int or s < 0 for s in slots):
        raise ValueError("invalid reviewer capacity")
    if history and history.keys.intersection(c.key for c in cases):
        raise ValueError("development and evaluation cases overlap")
    if policy in ("learned", "correlation") and not history:
        raise ValueError("development history required")
    if policy == "none":
        return []
    rng = random.Random(seed)
    ranked = []
    for i, c in enumerate(cases):
        signals = dict(first=len(cases)-i, random=rng.random(), uncertainty=c.uncertainty,
                       disagreement=float(c.cell[0]), severity=c.severity, shift=c.shift)
        if history:
            signals["learned"], signals["correlation"] = history.rates.get(c.cell, (.5, .5))
        mix = dict(uncertainty=1, disagreement=1, shift=1)
        if history:
            mix.update(correlation=1, learned=1)
        use = (mix if weights is None else weights) if policy == "hybrid" else {policy: 1}
        if not use or any(k not in signals or not math.isfinite(w) or w < 0 for k,w in use.items()):
            raise ValueError("invalid weight or missing signal")
        parts = {k: float(w*signals[k]) for k,w in use.items()}
        priority = sum(parts.values()) / (c.cost if per_cost else 1)
        ranked.append((-priority, rng.random(), i, parts))
    queue = []
    for negative, _, i, parts in sorted(ranked):
        if not any(slots):
            break
        c = cases[i]
        if c.cost <= budget:
            reviewer = slots.index(max(slots))
            slots[reviewer] -= 1
            budget -= c.cost
            queue.append(Assignment(c.key, reviewer, -negative, parts))
    return queue


def benchmark(cases: list[Case], references: dict[str, int], budgets: list[float], *,
              history: History, seed: int = 0, sensitivity: float = .9,
              induced: float = .02, capacities: list[int] | None = None) -> list[dict]:
    """Expected post-review error for a fixed panel and hypothetical reviewer."""
    _check(cases, references)
    wrong = np.array([c.prediction != references[c.key] for c in cases])
    gain = expected_gain(wrong, sensitivity, induced)
    results = []
    for budget in budgets:
        for policy in POLICIES:
            start = perf_counter()
            queue = allocate(cases, policy, budget, history=history, seed=seed, capacities=capacities)
            elapsed = perf_counter()-start
            selected = {a.key for a in queue}
            mask = np.array([c.key in selected for c in cases])
            cost = sum(c.cost for c in cases if c.key in selected)
            removed = float(gain[mask].sum())
            results.append(dict(policy=policy, budget=budget, cost=cost, seed=seed,
                                sensitivity=sensitivity, induced=induced, reviewed=len(queue),
                                residual_risk=float((wrong.sum()-removed)/len(cases)),
                                coverage=float((~mask).mean()), elapsed_s=elapsed,
                                net_per_cost=removed/cost if cost else None,
                                unnecessary_review_rate=float((~wrong[mask]).mean()) if mask.any() else None))
    return results
