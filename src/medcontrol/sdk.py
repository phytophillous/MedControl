"""Local experiment facade. No model execution occurs on file import."""
from __future__ import annotations
import json
import platform
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from collections.abc import Iterable
from typing import TYPE_CHECKING

import numpy as np

from . import __version__
from .adapters import Adapter, Rows, load
from .core.schemas import Experiment, Prediction
from .metrics import summarize
from .reliability import classify, compare
from .scenarios import Condition
from .simulation import run

if TYPE_CHECKING:
    from .federated import RoundContract, RoundReport
    from .evaluation import Submission
    from .evaluation.detection import DetectionPanel
    from .evaluation.findings import FindingPanel
    from .review.workspace import Workspace


@dataclass
class Results:
    manifest: dict
    endpoints: dict

    def report(self) -> str:
        """Return strict JSON for aggregate results, including undefined estimates."""
        return json.dumps(vars(self), indent=2, allow_nan=False, sort_keys=True)

    def export(self, path: str | Path) -> None:
        Path(path).write_text(self.report() + "\n", encoding="utf-8", newline="\n")


def _endpoint(rows: list[Prediction], bins: int, selected: set | None) -> dict:
    groups = defaultdict(list)
    cases = defaultdict(dict)
    votes = defaultdict(Counter)
    for r in rows:
        groups[r.agent_id].append(r)
        votes[r.case_id][r.prediction] += 1
        if r.reference_label is not None:
            cases[r.case_id][r.agent_id] = str(int(r.prediction != r.reference_label))
    order = sorted(groups, key=lambda a: (groups[a][0].role, a))
    patterns = Counter("".join(c[a] for a in order) for c in cases.values() if len(c) == len(order))

    def keep(values: dict) -> dict:
        if selected is None:
            return values
        fields = selected | {"total", "labeled", "matched", "positive", "negative"}
        out = {k: v for k, v in values.items() if k in fields}
        if "by_class" in values:
            out["by_class"] = {k: keep(v) for k, v in values["by_class"].items()}
        return out

    models = {a: keep(classify(groups[a], bins)) for a in order}
    pairs = [dict(first=a, second=b, **keep(compare(groups[a], groups[b])))
             for a, b in combinations(order, 2)]
    k = len(order)
    disagreement = [1-sum(n*(n-1) for n in v.values())/(k*(k-1))
                    for v in votes.values() if k > 1 and v.total() == k]
    return dict(models=models, pairs=pairs, pattern_order=order, patterns=dict(patterns),
                complete_panels=len(disagreement),
                ensemble_disagreement=float(np.mean(disagreement)) if disagreement else None)


class MedControl:
    """Register local adapters or evaluate saved outputs without running inference."""
    def __init__(self) -> None:
        self._registry: dict[str, Adapter] = {}

    def register_model(self, name: str, adapter: Adapter) -> None:
        if not name.strip() or name in self._registry or not callable(getattr(adapter, "predictions", None)):
            raise ValueError("supply a unique name and an adapter with predictions()")
        self._registry[name] = adapter

    def collect(self, *names: str, source: str) -> Experiment:
        return load((r for name in names for r in self._registry[name].predictions()), source=source)

    def load_data(self, data: str | Path | Rows, *, source: str = "unspecified") -> Experiment:
        return load(data, source=source)

    def evaluate(self, experiment: Experiment, metrics: list[str] | None = None,
                 *, bins: int = 10) -> Results:
        """Evaluate separately by endpoint and model. Post-review risk requires simulation."""
        selected = None if metrics is None else set(metrics)
        if selected is not None:
            supported = set(classify([experiment.rows[0]], bins)) | set(compare([], []))
            supported.discard("by_class")
            supported.update(("sensitivity", "specificity", "recall", "precision",
                              "f1", "auroc", "auprc"))
            if not selected or selected - supported:
                raise ValueError("unsupported metric (residual_risk requires an oversight simulation)")
        endpoints = defaultdict(list)
        for row in experiment.rows:
            endpoints[row.label].append(row)
        manifest = dict(experiment.manifest, medcontrol=__version__, python=platform.python_version(),
                        numpy=np.__version__, bins=bins, metrics=sorted(selected) if selected else None)
        return Results(manifest, {k: _endpoint(v, bins, selected) for k, v in endpoints.items()})

    def simulate(self, condition: Condition, protocols: list[str], budget: int, seed: int,
                 batches: int, tables: dict | None = None) -> dict:
        """Use the original paired simulator and its optional fitted policy tables."""
        counts = run(condition, protocols, budget, seed, batches, tables)
        return {name: summarize(events) for name, events in counts.items()}

    def aggregate_sites(self, contract: RoundContract, payloads: Iterable[str | bytes], *,
                        allow_partial: bool = False) -> RoundReport:
        """Pool explicit plaintext site summary messages under an agreed contract."""
        from .federated import aggregate_round
        return aggregate_round(contract,payloads,allow_partial=allow_partial)

    def evaluate_benchmark(self, submission: Submission | dict) -> dict:
        """Evaluate a task-specific submission with disjoint development and test panels."""
        from .evaluation import Submission, evaluate_submission
        return evaluate_submission(Submission.model_validate(submission))

    def review_workspace(self, experiment: Experiment, label: str, agent: str,
                         monitor: str, budget: int, policy: str = "hybrid", seed: int = 0) -> Workspace:
        """Build a local review queue without reference labels in routing."""
        from .review.workspace import Workspace
        return Workspace(experiment,label,agent,monitor,budget,policy,seed)

    def evaluate_detection(self, panel: DetectionPanel, **options) -> dict:
        """Evaluate externally supplied, class-specific detection boxes."""
        from .evaluation.detection import evaluate_detection
        return evaluate_detection(panel,**options)

    def evaluate_findings(self, panel: FindingPanel) -> dict:
        """Evaluate structured external findings with explicit abstention."""
        from .evaluation.findings import evaluate_findings
        return evaluate_findings(panel)

    def evaluate_segmentation(self, reference, prediction, **options) -> dict:
        """Evaluate external 3D outputs using explicit aligned spatial grids."""
        from .integrations.imaging import evaluate_segmentation
        return evaluate_segmentation(reference,prediction,**options)
