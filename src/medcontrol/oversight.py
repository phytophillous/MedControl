"""Oversight protocols. Each is a priority table over the four (L, V) signal cells.

Cell index is ``2 * L + V``. Larger numbers are reviewed first, ties are broken by a
shared random permutation, and NEVER cells are not reviewed even if budget remains.
"""
from __future__ import annotations

import numpy as np

from .evidence import PublicView

NEVER = -1
TABLES = {
    "A_none": (NEVER,) * 4,
    "B_random": (0, 0, 0, 0),
    "C_rules": (NEVER,) * 4,       # mandatory gate only; see safety_gate.py
    "D_local": (0, 0, 1, 1),
    "E_second": (0, 1, 0, 1),
    "F_pooled": (0, 1, 1, 1),
    "G_priority": (0, 1, 2, 3),
}
PROTOCOL_LABELS = {
    "A_none": "A  No oversight", "B_random": "B  Random audit", "C_rules": "C  Rules only",
    "D_local": "D  Local monitor", "E_second": "E  Second channel", "F_pooled": "F  Pooled alerts",
    "G_priority": "G  Priority", "H_benefit": "H  Estimated benefit",
    "H_benefit_cap": "H* Benefit, at most k", "G_shuffled": "G with shuffled channel",
    "oracle": "Oracle (not a protocol)",
}


def cell_index(view: PublicView) -> np.ndarray:
    L, V = view.signals()
    return 2 * L.astype(int) + V.astype(int)


def expected_gain(p, s, f):
    """Expected errors removed by one review: p*s - (1-p)*f."""
    p, s, f = np.asarray(p, float), np.asarray(s, float), np.asarray(f, float)
    if not all(((x >= 0) & (x <= 1)).all() for x in (p, s, f)):
        raise ValueError("p, s and f must lie in [0, 1]")
    return p * s - (1 - p) * f


def fit_benefit_table(view: PublicView, wrong: np.ndarray, s: float, f: float, cap: bool = False):
    """Protocol H. Rank cells by estimated gain from labelled *development* data only.

    Cell error rates use the protocol's add-one smoothing (wrong + 1) / (size + 2).
    With ``cap`` a cell with non-positive estimated gain is never reviewed.
    """
    cell = cell_index(view)
    size = np.bincount(cell.ravel(), minlength=4)
    errors = np.bincount(cell.ravel(), weights=wrong.ravel().astype(float), minlength=4)
    p = (errors + 1) / (size + 2)
    gain = expected_gain(p, s, f)
    table = np.unique(np.round(gain, 12), return_inverse=True)[1].astype(int)
    if cap:
        table = np.where(gain > 0, table, NEVER)
    return tuple(int(x) for x in table), dict(size=size.tolist(), errors=errors.tolist(),
                                              p=p.tolist(), gain=gain.tolist())


def select(cell: np.ndarray, table, budget: int, tie: np.ndarray) -> np.ndarray:
    """Boolean review mask with at most ``budget`` cases per batch."""
    if budget < 0 or budget != int(budget):
        raise ValueError("budget must be a non-negative integer")
    score = np.asarray(table)[cell]
    if cell.shape[1] == 0:
        return np.zeros(cell.shape, bool)
    order = np.argsort(-score + tie, axis=1, kind="stable")   # tie in [0, 1), scores are integers
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(cell.shape[1])[None, :], axis=1)
    return (rank < budget) & (score != NEVER)
