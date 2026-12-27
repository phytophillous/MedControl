"""Experimental conditions and the evaluator-only reference for synthetic paired exams.

A case is one side-specific finding on a prior and a current chest exam. The
reference is two presence bits. Labels are coded ``2 * prior + current``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np

LABELS = ("absent", "new", "resolved", "persistent")
NEW = 1
INDETERMINATE = 4
# XOR masks: which presence bit an erroneous channel gets wrong.
PRIOR_BIT, CURRENT_BIT = 2, 1
FAMILIES = {
    # family: (agent mask, monitor mask)
    "prior": (PRIOR_BIT, PRIOR_BIT),
    "current": (CURRENT_BIT, CURRENT_BIT),
    "omission": (CURRENT_BIT, CURRENT_BIT),      # only findings present now can be omitted
    "mismatch": (PRIOR_BIT, CURRENT_BIT),        # both may err, but never identically
}
# Independent named random streams, so no component's draws depend on another's.
STREAMS = {name: i for i, name in enumerate(
    ("truth", "agent", "local", "shared", "monitor", "tie", "correct", "corrupt", "shuffle", "gate"))}


def stream(seed: int, name: str) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(seed), STREAMS[name]]))


@dataclass(frozen=True)
class Condition:
    """One fully specified simulated condition. Counts are per batch."""

    n: int = 40
    truth_counts: tuple = (10, 10, 10, 10)   # absent, new, resolved, persistent
    n_local: int = 4        # wrong draft that contradicts the agent's own summary
    n_inherited: int = 4    # wrong draft and wrong summary, coherent with each other
    n_monitor: int = 8      # errors of the second evidence channel (its marginal, fixed)
    overlap: int | None = 1 # inherited errors the second channel repeats; None = emergent
    pool: str = "all"       # where its other errors fall: "all" non-inherited cases or "clean" only
    family: str = "prior"
    placement: str = "random"       # "selective": inherited errors only on prior-positive cases
    monitor_weight: float = 1.0     # emergent mode: relative error weight on prior-positive cases
    s_local: float = 0.9            # P(review fixes a wrong draft), by error mechanism
    s_inherited: float = 0.9
    f: float = 0.02                 # P(review breaks a correct draft)

    def __post_init__(self):
        object.__setattr__(self, "truth_counts", tuple(int(x) for x in self.truth_counts))
        n, W = self.n, self.n_local + self.n_inherited
        if self.family not in FAMILIES:
            raise ValueError(f"unknown family {self.family!r}")
        if self.placement not in ("random", "selective") or self.pool not in ("all", "clean"):
            raise ValueError("placement must be random/selective and pool must be all/clean")
        if len(self.truth_counts) != 4 or min(self.truth_counts) < 0 or sum(self.truth_counts) != n:
            raise ValueError("truth_counts must be four non-negative counts summing to n")
        if min(self.n_local, self.n_inherited, self.n_monitor) < 0:
            raise ValueError("error counts must be non-negative")
        if W > self.eligible or self.n_monitor > self.eligible:
            raise ValueError("more errors than eligible cases")
        if self.placement == "selective" and self.n_inherited > self.truth_counts[2] + self.truth_counts[3]:
            raise ValueError("not enough prior-positive cases for selective placement")
        if self.placement == "selective" and self.family == "omission":
            raise ValueError("selective placement is not defined for the omission family")
        if self.overlap is not None:
            pool = self.eligible - self.n_inherited - (self.n_local if self.pool == "clean" else 0)
            rest = self.n_monitor - self.overlap
            if not 0 <= self.overlap <= min(self.n_inherited, self.n_monitor) or rest > pool:
                raise ValueError("overlap is infeasible for these marginals")
        elif self.pool == "clean":
            raise ValueError("emergent overlap uses pool='all'")
        if self.monitor_weight <= 0:
            raise ValueError("monitor_weight must be positive")
        if not all(0 <= x <= 1 for x in (self.s_local, self.s_inherited, self.f)):
            raise ValueError("reviewer probabilities must lie in [0, 1]")

    @property
    def eligible(self) -> int:
        """Cases that can carry an error under this family."""
        return self.truth_counts[1] + self.truth_counts[3] if self.family == "omission" else self.n

    def but(self, **changes) -> "Condition":
        return replace(self, **changes)

    def to_dict(self) -> dict:
        return asdict(self)


def draw_truth(cond: Condition, seed: int, batches: int) -> np.ndarray:
    """Evaluator-only reference labels, shape (batches, n)."""
    base = np.repeat(np.arange(4, dtype=np.int8), cond.truth_counts)
    order = np.argsort(stream(seed, "truth").random((batches, cond.n)), axis=1)
    return base[order]


def smallest(keys: np.ndarray, count: int) -> np.ndarray:
    """Mask of the ``count`` smallest keys per row. Masks are nested in ``count``."""
    rank = np.argsort(np.argsort(keys, axis=1, kind="stable"), axis=1, kind="stable")
    return rank < count
