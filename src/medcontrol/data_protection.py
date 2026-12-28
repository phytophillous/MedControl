"""Local research controls for synthetic or appropriately licensed public data.

Case aliases are scoped to one minimization call. They do not guarantee
anonymity, and aggregate counts can disclose rare outcomes. Callers must
provide approved, non-sensitive task, model, round, site and cohort aliases.
This process-local store is neither an authentication service nor encrypted
storage. The trusted host provisions bearer credentials and controls access to
the process itself. Retention removes store entries on access or explicit
purge; it cannot erase copies, exports or process memory securely.
"""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import math
import secrets
from threading import Lock
import time

from .core.schemas import Experiment, Name, Prediction, Record
from .federated import RoundContract, SiteCohort, SiteSummary, summarize_site


def minimize_predictions(rows: Iterable[Prediction]) -> tuple[Prediction, ...]:
    """Retain only fields necessary for local paired counts and contract checks.

    A fresh random mapping preserves equality of case IDs within this batch.
    Scores, uncertainty, confidence and timestamps are omitted. The mapping
    is discarded before return and should never cross the site boundary.
    """
    batch = tuple(rows)
    if not batch:
        return ()
    validated = Experiment(rows=batch).rows
    aliases: dict[str, str] = {}
    used = {row.case_id for row in validated}
    minimized = []
    for row in validated:
        if row.case_id not in aliases:
            alias = secrets.token_hex(16)
            while alias in used:
                alias = secrets.token_hex(16)
            aliases[row.case_id] = alias
            used.add(alias)
        minimized.append(Prediction(
            case_id=aliases[row.case_id], task=row.task, label=row.label,
            n_classes=row.n_classes, agent_id=row.agent_id,
            model_version=row.model_version, role=row.role,
            prediction=row.prediction, reference_label=row.reference_label,
        ))
    return tuple(minimized)


class Role(str, Enum):
    ANALYST = "analyst"
    AUDITOR = "auditor"


class AccessGrant(Record):
    site_id: Name
    role: Role


@dataclass(frozen=True)
class AuditEvent:
    timestamp: datetime
    action: str
    outcome: str


class ResearchStore:
    """Site-scoped access to aggregate summaries and redacted audit events.

    Analysts can create and read summaries for their site. Auditors can read
    that site's audit events only. The caller must provision unique, secret
    bearer credentials outside the store. Denials with a recognized credential
    are recorded in its own site's audit trail; unknown credentials have no
    attributable site. Durations use elapsed seconds from a monotonic clock.
    """

    def __init__(self, grants: Mapping[str, AccessGrant], *,
                 artifact_retention: float, audit_retention: float,
                 clock: Callable[[], float] = time.monotonic):
        for duration in (artifact_retention, audit_retention):
            if (type(duration) not in (int, float) or not math.isfinite(duration)
                    or duration <= 0):
                raise ValueError("retention must be positive finite seconds")
        self._grants = {token: AccessGrant.model_validate(grant)
                        for token, grant in grants.items()}
        if any(not isinstance(token, str) or not token for token in self._grants):
            raise ValueError("credentials must be nonempty strings")
        self._artifact_retention = artifact_retention
        self._audit_retention = audit_retention
        self._clock = clock
        self._lock = Lock()
        self._artifacts: dict[tuple[str, str], tuple[float, SiteSummary]] = {}
        self._events: dict[str, list[tuple[float, AuditEvent]]] = {}

    def _record(self, site_id: str, action: str, outcome: str) -> None:
        event = AuditEvent(datetime.now(timezone.utc), action, outcome)
        self._events.setdefault(site_id, []).append((self._clock() + self._audit_retention, event))

    def _authorize(self, credential: str, site_id: str, role: Role, action: str) -> None:
        grant = self._grants.get(credential) if isinstance(credential, str) else None
        if grant is None or grant.site_id != site_id or grant.role != role:
            if grant is not None:
                self._record(grant.site_id, action, "denied")
            raise PermissionError("access denied")

    def _purge(self) -> None:
        now = self._clock()
        self._artifacts = {key: entry for key, entry in self._artifacts.items()
                           if entry[0] > now}
        for site_id, events in list(self._events.items()):
            retained = [entry for entry in events if entry[0] > now]
            if retained:
                self._events[site_id] = retained
            else:
                del self._events[site_id]

    def purge_expired(self) -> None:
        """Maintenance hook for the trusted host to enforce retention when idle."""
        with self._lock:
            self._purge()

    def create_summary(self, credential: str, contract: RoundContract, site: SiteCohort,
                       rows: Iterable[Prediction]) -> str:
        """Minimize local rows and retain their validated aggregate under an opaque key."""
        with self._lock:
            self._purge()
            self._authorize(credential, site.site_id, Role.ANALYST, "create_summary")
        # Iterating caller-provided data can be slow or call back into this store.
        # Grants are fixed for the lifetime of the store.
        try:
            summary = summarize_site(contract, site, minimize_predictions(rows))
        except Exception:
            with self._lock:
                self._purge()
                self._record(site.site_id, "create_summary", "error")
            raise
        with self._lock:
            self._purge()
            artifact_id = secrets.token_hex(16)
            while (site.site_id, artifact_id) in self._artifacts:
                artifact_id = secrets.token_hex(16)
            self._artifacts[(site.site_id, artifact_id)] = (
                self._clock() + self._artifact_retention, summary)
            self._record(site.site_id, "create_summary", "allowed")
            return artifact_id

    def read_summary(self, credential: str, site_id: str, artifact_id: str) -> SiteSummary:
        with self._lock:
            self._purge()
            self._authorize(credential, site_id, Role.ANALYST, "read_summary")
            entry = self._artifacts.get((site_id, artifact_id))
            if entry is None:
                self._record(site_id, "read_summary", "unavailable")
                raise KeyError("summary unavailable")
            self._record(site_id, "read_summary", "allowed")
            return entry[1]

    def read_audit(self, credential: str, site_id: str) -> tuple[AuditEvent, ...]:
        with self._lock:
            self._purge()
            self._authorize(credential, site_id, Role.AUDITOR, "read_audit")
            self._record(site_id, "read_audit", "allowed")
            return tuple(event for _, event in self._events[site_id])
