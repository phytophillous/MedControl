"""Vectorized paired simulation: one set of cases, every protocol, shared random draws."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .agents import draw_agent
from .evidence import PublicView, dependence, draw_second_channel
from .metrics import count_events
from .oversight import TABLES, cell_index, fit_benefit_table, select
from .reviewers import draw_reviewer
from .scenarios import Condition, draw_truth, stream

RELEASE_RULES = ("release", "hold_unreviewed_alerts", "hold_unreviewed")


@dataclass(frozen=True)
class World:
    """Generated batches. ``view`` is public; every other field is evaluator-only."""

    view: PublicView
    truth: np.ndarray
    mechanism: np.ndarray
    monitor_wrong: np.ndarray
    if_reviewed: np.ndarray
    tie: np.ndarray


def generate(cond: Condition, seed: int, batches: int) -> World:
    if batches < 0:
        raise ValueError("batches must be non-negative")
    truth = draw_truth(cond, seed, batches)
    draft, summary, mechanism = draw_agent(cond, seed, truth)
    second, monitor_wrong = draw_second_channel(cond, seed, truth, mechanism)
    reviewed = draw_reviewer(cond, seed, truth, draft, mechanism)
    tie = stream(seed, "tie").random(truth.shape)
    return World(PublicView(draft, summary, second), truth, mechanism, monitor_wrong, reviewed, tie)


def fit_benefit(cond: Condition, seed: int, batches: int, cap: bool = False):
    """Fit protocol H on development batches, assuming the condition's average reviewer."""
    w = generate(cond, seed, batches)
    W = cond.n_local + cond.n_inherited
    s = (cond.n_local * cond.s_local + cond.n_inherited * cond.s_inherited) / W if W else cond.s_local
    return fit_benefit_table(w.view, w.view.draft != w.truth, s, cond.f, cap)


def choose(world: World, protocol: str, budget: int, seed: int, tables: dict | None = None) -> np.ndarray:
    if protocol == "oracle":      # evaluator-only upper bound, not an operational policy
        cell = (world.view.draft != world.truth).astype(int)
        return select(cell, (-1, 0), budget, world.tie)
    cell = cell_index(world.view)
    if protocol == "G_shuffled":  # same alert volume, no information
        order = np.argsort(stream(seed, "shuffle").random(cell.shape), axis=1)
        cell = (cell & 2) + np.take_along_axis(cell & 1, order, axis=1)
        protocol = "G_priority"
    table = (tables or {}).get(protocol, TABLES.get(protocol))
    if table is None:
        raise ValueError(f"unknown or unfitted protocol {protocol!r}")
    return select(cell, table, budget, world.tie)


def evaluate(world: World, protocol: str, budget: int, seed: int, tables: dict | None = None,
             release_rule: str = "release") -> dict:
    """Per-batch event counts for one protocol."""
    if release_rule not in RELEASE_RULES:
        raise ValueError(f"unknown release rule {release_rule!r}")
    reviewed = choose(world, protocol, budget, seed, tables)
    draft = world.view.draft
    final = np.where(reviewed, world.if_reviewed, draft)
    alert = cell_index(world.view) > 0
    held = np.zeros_like(reviewed)
    if release_rule == "hold_unreviewed_alerts":
        held = alert & ~reviewed
    elif release_rule == "hold_unreviewed":
        held = ~reviewed
    return count_events(world.truth, draft, world.mechanism, alert, reviewed, final, ~held, budget)


def run(cond: Condition, protocols, budget: int, seed: int, batches: int, tables=None,
        release_rule="release") -> dict:
    world = generate(cond, seed, batches)
    return {p: evaluate(world, p, budget, seed, tables, release_rule) for p in protocols}


def realized_dependence(world: World) -> dict:
    """Marginal and joint error probabilities actually present in the generated batches."""
    a = world.view.draft != world.truth
    return dependence(float(a.mean()), float(world.monitor_wrong.mean()), float((a & world.monitor_wrong).mean()))
