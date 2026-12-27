"""Local review session. Decisions are append-only and never update model records."""
import json

from ..core.schemas import Experiment
from ..reliability import distribution
from . import Case, Feedback, allocate


class Workspace:
    def __init__(self, data: Experiment, label: str, agent: str, monitor: str,
                 budget: int, policy: str = "hybrid", seed: int = 0):
        if agent == monitor:
            raise ValueError("choose two different models")
        rows = {(r.case_id,r.agent_id): r for r in data.rows if r.label == label}
        self.cases = {}
        self.classes = {}
        for (key, model), row in rows.items():
            if model != agent or (key, monitor) not in rows:
                continue
            p = distribution(row)
            u = row.uncertainty
            if u is None and row.confidence is not None:
                u = 1-row.confidence
            if u is None and p is not None:
                u = 1-p[row.prediction]
            if u is None:
                raise ValueError("supply uncertainty, confidence or probabilities for each draft")
            self.classes[key] = row.n_classes
            self.cases[key] = Case(key, row.prediction, rows[key, monitor].prediction, u)
        if not self.cases:
            raise ValueError("no paired predictions")
        self.queue = allocate(list(self.cases.values()), policy, budget, seed=seed)
        self._feedback: list[Feedback] = []

    def next_case(self) -> dict | None:
        if len(self._feedback) == len(self.queue):
            return None
        a = self.queue[len(self._feedback)]
        return dict(vars(self.cases[a.key]), components=dict(a.components), priority=a.priority)

    def record(self, decision: Feedback) -> None:
        current = self.next_case()
        if not current or current["key"] != decision.key:
            raise ValueError("decision must address the current case")
        if decision.correction is not None and (decision.correction >= self.classes[decision.key]
                                                or decision.correction == current["prediction"]):
            raise ValueError("select a different valid class")
        self._feedback.append(decision)

    def export(self) -> str:
        return json.dumps([d.model_dump() for d in self._feedback], allow_nan=False)
