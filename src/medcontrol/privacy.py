"""Local summary exchange simulator for synthetic, non-sensitive data."""
from dataclasses import dataclass
import math
from typing import Protocol

import numpy as np

from .core.schemas import Experiment
from .evidence import dependence


@dataclass(frozen=True)
class Summary:
    schema: tuple[str, ...]
    cells: tuple[int, int, int, int]

    def __post_init__(self):
        if len(self.cells)!=4 or any(type(c) is not int or c<0 for c in self.cells) or not sum(self.cells):
            raise ValueError("need a nonempty 2x2 count table")


class SecureSum(Protocol):
    """External site client contract. Implement transport and participant checks separately."""
    def submit(self, summary: Summary) -> None: ...
    def total(self) -> Summary: ...


def local(data: Experiment, label: str, agent: str, monitor: str) -> Summary:
    if agent == monitor:
        raise ValueError("distinct models required")
    rows = {(r.case_id,r.agent_id): r for r in data.rows if r.label == label}
    cells = [0]*4
    schema = ()
    for (key, name), a in rows.items():
        b = rows.get((key,monitor))
        if name != agent or b is None or None in (a.reference_label,b.reference_label):
            continue
        schema = (a.task,label,str(a.n_classes),agent,a.model_version,monitor,b.model_version)
        cells[2*(a.prediction!=a.reference_label)+(b.prediction!=b.reference_label)] += 1
    return Summary(schema,tuple(cells))


def aggregate(sites: list[Summary]) -> dict:
    """Plaintext pooling of disjoint sites under a common contract."""
    if not sites or any(s.schema != sites[0].schema for s in sites):
        raise ValueError("need comparable site summaries")
    counts = [sum(v) for v in zip(*(s.cells for s in sites))]
    n = sum(counts)
    _,b,a,j = counts
    stats = dependence((a+j)/n,(b+j)/n,j/n)
    return dict(n=n, **{k:float(v) if math.isfinite(v) else None for k,v in stats.items()})


def noise_trial(summary: Summary, epsilon: float, seed: int) -> float:
    """Synthetic utility experiment only. Seeded noise provides no privacy guarantee."""
    if not math.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("positive epsilon required")
    noisy = np.maximum(0,np.array(summary.cells)+np.random.default_rng(seed).laplace(0,1/epsilon,4))
    return float(abs(noisy-summary.cells).sum()/sum(summary.cells))
