"""Patient-level pure-DP releases for a local trusted curator.

Each patient contributes at most one unit to one paired-error cell. Add/remove
adjacency is over patients, including patients whose outcomes are missing.
Missing pairs contribute zero. A ledger must cover all overlapping datasets and
queries within a privacy scope. The ledger contains sensitive retry metadata;
keep it private and retain its state. Copying, rolling back or replacing the
ledger bypasses its accounting. This module does not provide a network service.
"""
import hashlib
import hmac
import json
import math
import secrets
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from .core.schemas import Name, Record
from .core.paired_counts import paired_dependence


MAX_I64 = 2**63 - 1
PositiveMicroepsilon = Annotated[int, Field(strict=True, gt=0, le=MAX_I64)]
Count = Annotated[int, Field(strict=True, ge=0)]
StrictBoolean = Annotated[bool, Field(strict=True)]
Cells = tuple[Count, Count, Count, Count]


class PatientPair(Record):
    patient_id: Name
    first_wrong: StrictBoolean | None
    second_wrong: StrictBoolean | None


class DependenceMetrics(Record):
    n: Count
    agent_error: float | None
    monitor_error: float | None
    joint_error: float | None
    phi: float | None
    jaccard: float | None
    p_monitor_given_agent: float | None
    p_agent_given_monitor: float | None


class PrivateRelease(Record):
    scope_id: Name
    query_id: Name
    microepsilon: PositiveMicroepsilon
    delta: Literal[0] = 0
    cells: Cells
    metrics: DependenceMetrics


class BudgetStatus(Record):
    total_microepsilon: PositiveMicroepsilon
    spent_microepsilon: Count
    remaining_microepsilon: Count
    delta: Literal[0] = 0


class _Scope(Record):
    scope_id: Name
    total_microepsilon: PositiveMicroepsilon


class _Query(Record):
    query_id: Name
    microepsilon: PositiveMicroepsilon


def _patient_counts(patients: Iterable[PatientPair]) -> tuple[Cells, tuple[PatientPair, ...]]:
    rows = sorted((PatientPair.model_validate(p) for p in patients), key=lambda p: p.patient_id)
    if len({p.patient_id for p in rows}) != len(rows):
        raise ValueError("one record per patient is required")
    counts = [0, 0, 0, 0]
    for patient in rows:
        a, b = patient.first_wrong, patient.second_wrong
        if a is not None and b is not None:
            counts[2 * int(a) + int(b)] += 1
    return tuple(counts), tuple(rows)


def _mechanism(microepsilon: int):
    """OpenDP's integer Laplace mechanism on a unit L1-sensitive vector."""
    try:
        import opendp.prelude as dp
    except ImportError:
        raise RuntimeError("install the optional OpenDP dependency to release statistics") from None
    # OpenDP 0.17 requires the contrib feature for this constructor.
    # This integration has no independent audit.
    dp.enable_features("contrib")
    # Use a conservative floating-point bound on the exact rational budget.
    target = math.nextafter(microepsilon / 1_000_000, -math.inf)
    scale = math.nextafter(1 / target, math.inf)
    measurement = dp.m.make_laplace(
        dp.vector_domain(dp.atom_domain(T=dp.i64)),
        dp.l1_distance(T=dp.i64),
        scale=scale,
    )
    if not measurement.check(1, target):
        raise RuntimeError("OpenDP privacy map exceeds the allocated epsilon")
    return measurement


def _metrics(cells: Cells) -> DependenceMetrics:
    return DependenceMetrics(n=sum(cells), **paired_dependence(cells))


class PrivacyLedger:
    """Persistent basic sequential composition in integer microepsilon units.

    Scope IDs, query IDs and requested epsilon values must be public and chosen
    independently of private outcomes. One microepsilon is exactly 1/1,000,000. Retries reuse persisted noise for the identical input and
    epsilon. Errors and the ledger's private state are confined to the curator.
    """

    def __init__(self, path: str | Path, *, scope_id: str, total_microepsilon: int):
        self._scope = _Scope(scope_id=scope_id, total_microepsilon=total_microepsilon)
        self._path = Path(path).resolve()
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS scope (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    scope_id TEXT NOT NULL, total_microepsilon INTEGER NOT NULL,
                    fingerprint_key BLOB NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS releases (
                    query_id TEXT PRIMARY KEY, microepsilon INTEGER NOT NULL,
                    fingerprint BLOB NOT NULL, release_json TEXT NOT NULL
                )
            """)
            existing = db.execute(
                "SELECT scope_id, total_microepsilon, fingerprint_key FROM scope WHERE singleton = 1"
            ).fetchone()
            expected = (self._scope.scope_id, self._scope.total_microepsilon)
            if existing is None:
                self._fingerprint_key = secrets.token_bytes(32)
                db.execute("INSERT INTO scope VALUES (1, ?, ?, ?)",
                           (*expected, self._fingerprint_key))
            else:
                if existing[:2] != expected:
                    raise ValueError("ledger scope or fixed budget differs from stored configuration")
                self._fingerprint_key = existing[2]

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=30)

    def _check_identity(self, db: sqlite3.Connection) -> None:
        """Detect changed scope or a newly created ledger under an existing handle."""
        try:
            row = db.execute(
                "SELECT scope_id, total_microepsilon, fingerprint_key FROM scope WHERE singleton = 1"
            ).fetchone()
        except sqlite3.DatabaseError:
            raise RuntimeError("privacy ledger unavailable or changed") from None
        if row != (self._scope.scope_id, self._scope.total_microepsilon, self._fingerprint_key):
            raise RuntimeError("privacy ledger unavailable or changed")

    def budget(self) -> BudgetStatus:
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            self._check_identity(db)
            spent = db.execute("SELECT COALESCE(SUM(microepsilon), 0) FROM releases").fetchone()[0]
        total = self._scope.total_microepsilon
        return BudgetStatus(total_microepsilon=total, spent_microepsilon=spent,
                            remaining_microepsilon=total - spent)

    def release(self, query_id: str, patients: Iterable[PatientPair], *,
                microepsilon: int) -> PrivateRelease:
        """Reserve the budget and persist one noised release in one transaction."""
        query = _Query(query_id=query_id, microepsilon=microepsilon)
        counts, rows = _patient_counts(patients)
        canonical = json.dumps([p.model_dump(mode="json") for p in rows],
                               sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._check_identity(db)
            fingerprint = hmac.new(self._fingerprint_key, canonical, hashlib.sha256).digest()
            previous = db.execute(
                "SELECT microepsilon, fingerprint, release_json FROM releases WHERE query_id = ?",
                (query.query_id,),
            ).fetchone()
            if previous is not None:
                if previous[0] != query.microepsilon or not hmac.compare_digest(previous[1], fingerprint):
                    raise ValueError("query identifier already used with different inputs or epsilon")
                return PrivateRelease.model_validate_json(previous[2])
            spent = db.execute("SELECT COALESCE(SUM(microepsilon), 0) FROM releases").fetchone()[0]
            if spent + query.microepsilon > self._scope.total_microepsilon:
                raise ValueError("privacy budget exhausted")
            measure = _mechanism(query.microepsilon)
            cells = tuple(max(0, int(value)) for value in measure(list(counts)))
            release = PrivateRelease(scope_id=self._scope.scope_id, query_id=query.query_id,
                                     microepsilon=query.microepsilon, cells=cells,
                                     metrics=_metrics(cells))
            db.execute("INSERT INTO releases VALUES (?, ?, ?, ?)",
                       (query.query_id, query.microepsilon, fingerprint, release.model_dump_json()))
            return release
