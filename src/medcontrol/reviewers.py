"""Simulated reviewers. Truth is used here only to generate outcomes, never to route cases."""
from __future__ import annotations

import numpy as np

from .agents import INHERITED
from .scenarios import FAMILIES, Condition, stream

# Reviewer presets as Condition changes. "shared_matched" keeps the average correction
# probability over the eight default errors equal to "independent_0.8".
REVIEWERS = {
    "perfect": dict(s_local=1.0, s_inherited=1.0, f=0.0),
    "independent": dict(s_local=0.9, s_inherited=0.9, f=0.02),
    "shared_unmatched": dict(s_local=0.9, s_inherited=0.5, f=0.02),
    "independent_0.8": dict(s_local=0.8, s_inherited=0.8, f=0.02),
    "shared_matched": dict(s_local=1.0, s_inherited=0.6, f=0.02),
}


def draw_reviewer(cond: Condition, seed: int, truth, draft, mechanism) -> np.ndarray:
    """Label each case would carry if reviewed. Drawn once, so all policies are coupled."""
    s = np.where(mechanism == INHERITED, cond.s_inherited, cond.s_local)
    fixes = stream(seed, "correct").random(truth.shape) < s
    breaks = stream(seed, "corrupt").random(truth.shape) < cond.f
    wrong = draft != truth
    mask = FAMILIES[cond.family][0]
    return np.where(wrong, np.where(fixes, truth, draft), np.where(breaks, draft ^ mask, draft)).astype(np.int8)
