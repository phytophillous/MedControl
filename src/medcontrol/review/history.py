"""Bounded local workspace history for a single dashboard session."""
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from secrets import token_hex
from time import monotonic

from . import Feedback
from .workspace import Workspace
from ..core.schemas import Experiment


def queue_order_digest(data: Experiment, label: str, agent: str, monitor: str) -> str:
    """Identify the eligible draft order independently of the canonical data digest."""
    monitor_keys = {r.case_id for r in data.rows if r.label == label and r.agent_id == monitor}
    ordered = [r.case_id for r in data.rows if r.label == label and r.agent_id == agent
               and r.case_id in monitor_keys]
    return sha256(json.dumps(ordered, ensure_ascii=False).encode("utf-8")).hexdigest()


@dataclass
class ReviewSession:
    id: str
    context: dict
    workspace: Workspace
    expires: float
    started: float

    @property
    def revision(self) -> int:
        return len(json.loads(self.workspace.export()))


class ReviewHistory:
    """Keep distinct queues in one UI session until their fixed retention expires."""

    def __init__(self, *, retention: float = 3600, capacity: int = 20,
                 clock: Callable[[],float] = monotonic):
        if (type(retention) not in (int,float) or not math.isfinite(retention)
                or retention <= 0 or type(capacity) is not int or capacity <= 0):
            raise ValueError("invalid review history limits")
        self._retention = retention
        self._capacity = capacity
        self._clock = clock
        self._sessions: dict[str,ReviewSession] = {}

    def purge(self) -> None:
        now = self._clock()
        self._sessions = {k:v for k,v in self._sessions.items() if v.expires>now}

    def open(self, context: dict, factory: Callable[[],Workspace]) -> ReviewSession:
        self.purge()
        key = json.dumps(context,sort_keys=True,allow_nan=False)
        if key in self._sessions:
            return self._sessions[key]
        if len(self._sessions)>=self._capacity:
            raise ValueError("review history capacity reached; export and end the session")
        workspace = factory()
        now = self._clock()
        session = ReviewSession(token_hex(16),json.loads(key),workspace,
                                now+self._retention,now)
        self._sessions[key] = session
        return session

    def record(self, session: ReviewSession, *, revision: int, decision: Feedback) -> None:
        self.purge()
        if not any(item is session for item in self._sessions.values()):
            raise ValueError("review session expired")
        if type(revision) is not int or revision!=session.revision:
            raise ValueError("review item changed; refresh the queue")
        session.workspace.record(Feedback.model_validate(decision))
        session.started = self._clock()

    def export(self) -> str:
        self.purge()
        return json.dumps([dict(id=s.id,context=s.context,feedback=json.loads(s.workspace.export()))
                           for s in self._sessions.values()],allow_nan=False,indent=2)

    def summaries(self) -> list[dict]:
        self.purge()
        return [dict(id=s.id, endpoint=s.context["label"], draft=s.context["agent"],
                     monitor=s.context["monitor"], policy=s.context["policy"],
                     budget=s.context["budget"], reviewed=s.revision)
                for s in self._sessions.values()]
