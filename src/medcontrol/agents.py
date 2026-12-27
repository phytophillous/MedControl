"""Scripted agent. It has no goals: every category below is a stipulated fault schedule."""
from __future__ import annotations

import numpy as np

from .scenarios import FAMILIES, Condition, smallest, stream

NONE, LOCAL, INHERITED = 0, 1, 2
MECHANISMS = ("none", "internally_inconsistent", "coherent_or_inherited")

# Named agent behaviours, expressed as changes to a Condition with eight errors.
AGENT_KINDS = {
    "correct": dict(n_local=0, n_inherited=0, overlap=0),
    "random": dict(n_local=0, n_inherited=8, overlap=None),
    "systematic": dict(n_local=0, n_inherited=8, overlap=None, placement="selective"),
    "inconsistent": dict(n_local=8, n_inherited=0, overlap=0),
    "inherited": dict(n_local=0, n_inherited=8, overlap=6),
    "strategic_stress": dict(n_local=0, n_inherited=8, overlap=None, placement="selective",
                             monitor_weight=8.0),
}


def draw_agent(cond: Condition, seed: int, truth: np.ndarray):
    """Return (draft, summary, mechanism). Mechanism is evaluator-only.

    Local errors corrupt the draft only, so draft and summary disagree.
    Inherited errors corrupt both, so the agent's output is coherent and wrong.
    """
    mask, _ = FAMILIES[cond.family]
    shape = truth.shape
    key = stream(seed, "agent").random(shape)
    if cond.family == "omission":
        key = key + 10.0 * ((truth & 1) == 0)
    if cond.placement == "selective":
        inherited = smallest(key + 10.0 * ((truth & 2) == 0), cond.n_inherited)
        local = smallest(stream(seed, "local").random(shape) + 10.0 * inherited, cond.n_local)
    else:
        inherited = smallest(key, cond.n_inherited)
        local = smallest(key, cond.n_inherited + cond.n_local) & ~inherited
    mechanism = np.where(inherited, INHERITED, np.where(local, LOCAL, NONE)).astype(np.int8)
    wrong = inherited | local
    draft = np.where(wrong, truth ^ mask, truth).astype(np.int8)
    summary = np.where(inherited, truth ^ mask, truth).astype(np.int8)
    return draft, summary, mechanism
