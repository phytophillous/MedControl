"""Reproducible, task-specific benchmark submissions."""
from collections import defaultdict
from hashlib import sha256
import json

import numpy as np
from pydantic import Field

from ..core.schemas import Label, Name, Record, Unit
from ..review import Case, benchmark, fit
from ..statistics import bootstrap_mean


class Observation(Record):
    key: Name
    prediction: Label
    monitor: Label
    uncertainty: Unit
    severity: float = Field(ge=0, default=1, strict=True)
    shift: Unit = 0
    cost: float = Field(gt=0, default=1, strict=True)
    reference: Label


class Submission(Record):
    source: Name
    task: Name
    models: tuple[Name, Name]
    seed: Label
    budgets: tuple[Label, ...] = Field(min_length=1)
    sensitivity: Unit
    induced: Unit
    development: tuple[Observation, ...] = Field(min_length=1)
    batches: tuple[tuple[Observation, ...], ...] = Field(min_length=1)


def _split(rows):
    return ([Case(**r.model_dump(exclude={"reference"})) for r in rows],
            {r.key:r.reference for r in rows})


def evaluate_submission(plan: Submission) -> dict:
    """Compare every policy with random using whole paired batches."""
    if len(set(plan.budgets)) != len(plan.budgets) or len(set(plan.models)) != 2:
        raise ValueError("use distinct budgets and model aliases")
    history = fit(*_split(plan.development))
    seen = set(history.keys)
    runs = []
    grouped = defaultdict(list)
    for i, batch in enumerate(plan.batches):
        cases, truth = _split(batch)
        if seen.intersection(truth):
            raise ValueError("case repeated across splits or batches")
        seen.update(truth)
        alerts = [c for c in cases if c.prediction != c.monitor]
        false = sum(c.prediction==truth[c.key] for c in alerts)
        for row in benchmark(cases, truth, plan.budgets, history=history, seed=plan.seed+i,
                             sensitivity=plan.sensitivity, induced=plan.induced):
            runs.append(dict(row, batch=i, false_alert_rate=false/len(alerts) if alerts else None))
            grouped[row["budget"],row["policy"]].append(row["residual_risk"])
    summary = []
    for (budget, policy), values in grouped.items():
        diff = np.array(values)-grouped[budget,"random"]
        ci = bootstrap_mean(diff,plan.seed) if len(values)>1 else None
        summary.append(dict(budget=budget, policy=policy, mean_risk=float(np.mean(values)),
                            versus_random=float(diff.mean()), versus_random_ci95=ci))
    encoded = json.dumps(plan.model_dump(),sort_keys=True).encode()
    return dict(config=plan.model_dump(mode="json",exclude={"development","batches"}),
                sha256=sha256(encoded).hexdigest(), runs=runs, summary=summary)
