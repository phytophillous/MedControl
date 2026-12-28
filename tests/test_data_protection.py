from datetime import datetime, timezone
import json
from threading import Thread

import pytest

from medcontrol.core.schemas import Model, Prediction
from medcontrol.data_protection import AccessGrant, ResearchStore, Role, minimize_predictions
from medcontrol.federated import RoundContract, SiteCohort, summarize_site


@pytest.fixture
def panel():
    contract = RoundContract(
        round_id="study", task="classification", endpoint="target",
        first=Model(agent_id="a", model_version="v1"),
        second=Model(agent_id="b", model_version="v2", role="monitor"),
        class_mapping=("negative", "positive"), reference_definition="synthetic",
        expected_sites=(SiteCohort(site_id="site-a", cohort_id="cohort-a"),
                        SiteCohort(site_id="site-b", cohort_id="cohort-b")),
    )
    rows = []
    for case, outcomes in enumerate((((0, 0), (1, 0)), ((1, None), (1, 1)),
                                     ((0, 0), None), (None, (0, 1)))):
        for model, outcome in zip((contract.first, contract.second), outcomes):
            if outcome is None:
                continue
            prediction, reference = outcome
            rows.append(Prediction(
                **model.model_dump(), case_id=f"PRIVATE-CASE-{case}", task=contract.task,
                prediction=prediction, reference_label=reference, probability=0.8,
                uncertainty=0.2, confidence=0.9, timestamp=datetime.now(timezone.utc),
            ))
    return contract, rows


@pytest.fixture
def store():
    elapsed = [0.0]
    grants = {
        "secret-a": AccessGrant(site_id="site-a", role=Role.ANALYST),
        "audit-a": AccessGrant(site_id="site-a", role=Role.AUDITOR),
        "secret-b": AccessGrant(site_id="site-b", role=Role.ANALYST),
        "audit-b": AccessGrant(site_id="site-b", role=Role.AUDITOR),
    }
    return ResearchStore(grants, artifact_retention=10, audit_retention=20,
                         clock=lambda: elapsed[0]), elapsed


def test_minimization_preserves_counts_but_replaces_local_identity(panel):
    contract, rows = panel
    minimized = minimize_predictions(rows)
    aliases = {row.case_id for row in minimized}
    assert len(aliases) == 4
    assert minimized[0].case_id == minimized[1].case_id
    assert minimized[0].case_id != minimized[2].case_id
    assert aliases.isdisjoint(row.case_id for row in rows)
    assert aliases.isdisjoint(row.case_id for row in minimize_predictions(rows))
    for original, row in zip(rows, minimized):
        assert row.prediction == original.prediction
        assert row.reference_label == original.reference_label
        assert row.probability is row.probabilities is row.logit is None
        assert row.timestamp is row.confidence is row.uncertainty is None
        assert "PRIVATE-CASE" not in row.model_dump_json()
    site = contract.expected_sites[0]
    assert summarize_site(contract, site, minimized) == summarize_site(contract, site, rows)
    assert minimize_predictions([]) == ()
    with pytest.raises(ValueError, match="duplicate"):
        minimize_predictions([rows[0], rows[0]])


def test_site_and_role_authorization_and_redacted_audit(panel, store):
    contract, rows = panel
    service, _ = store
    a, b = contract.expected_sites
    artifact = service.create_summary("secret-a", contract, a, rows)
    summary = service.read_summary("secret-a", a.site_id, artifact)
    assert summary == summarize_site(contract, a, rows)
    assert "PRIVATE-CASE" not in summary.model_dump_json()
    assert "case_id" not in summary.model_dump_json()
    for credential in ("secret-b", "audit-a", "unknown"):
        with pytest.raises(PermissionError, match="access denied"):
            service.read_summary(credential, a.site_id, artifact)
    with pytest.raises(KeyError, match="summary unavailable"):
        service.read_summary("secret-b", b.site_id, artifact)

    def forbidden_rows():
        raise AssertionError("unauthorized call consumed local data")
        yield

    for credential in ("secret-b", "audit-a", "unknown"):
        with pytest.raises(PermissionError):
            service.create_summary(credential, contract, a, forbidden_rows())
    with pytest.raises(PermissionError):
        service.read_audit("secret-a", a.site_id)
    with pytest.raises(PermissionError):
        service.read_audit("audit-b", a.site_id)
    a_events = service.read_audit("audit-a", a.site_id)
    b_events = service.read_audit("audit-b", b.site_id)
    assert [(e.action, e.outcome) for e in a_events] == [
        ("create_summary", "allowed"), ("read_summary", "allowed"),
        ("read_summary", "denied"), ("create_summary", "denied"),
        ("read_audit", "denied"), ("read_audit", "allowed"),
    ]
    assert [(e.action, e.outcome) for e in b_events] == [
        ("read_summary", "denied"), ("read_summary", "unavailable"),
        ("create_summary", "denied"), ("read_audit", "denied"),
        ("read_audit", "allowed"),
    ]
    audit_json = json.dumps([vars(e) for e in a_events + b_events], default=str)
    for sensitive in ("PRIVATE-CASE", "secret-a", "unknown", "site-a", "site-b", artifact):
        assert sensitive not in audit_json


def test_retention_and_error_redaction(panel, store):
    contract, rows = panel
    service, elapsed = store
    site = contract.expected_sites[0]
    artifact = service.create_summary("secret-a", contract, site, rows)
    with pytest.raises(ValueError):
        service.create_summary("secret-a", contract, site, [rows[0], rows[0]])
    elapsed[0] = 9.99
    assert service.read_summary("secret-a", site.site_id, artifact).counts.matched == 2
    elapsed[0] = 10
    service.purge_expired()
    with pytest.raises(KeyError):
        service.read_summary("secret-a", site.site_id, artifact)
    assert [e.outcome for e in service.read_audit("audit-a", site.site_id)] == [
        "allowed", "error", "allowed", "unavailable", "allowed",
    ]
    elapsed[0] = 30
    assert [e.outcome for e in service.read_audit("audit-a", site.site_id)] == ["allowed"]


def test_summary_iterator_can_read_existing_artifact(panel, store):
    contract, rows = panel
    service, _ = store
    site = contract.expected_sites[0]
    original = service.create_summary("secret-a", contract, site, rows)
    completed = []

    def source():
        assert service.read_summary("secret-a", site.site_id, original).counts.matched == 2
        yield from rows

    def create():
        completed.append(service.create_summary("secret-a", contract, site, source()))

    worker = Thread(target=create, daemon=True)
    worker.start()
    worker.join(timeout=3)
    assert not worker.is_alive(), "caller iterator deadlocked the research store"
    assert len(completed) == 1
    assert service.read_summary("secret-a", site.site_id, completed[0]) == summarize_site(
        contract, site, rows)


@pytest.mark.parametrize("duration", [0, -1, float("nan"), float("inf"), True])
def test_retention_requires_positive_finite_duration(duration):
    with pytest.raises(ValueError):
        ResearchStore({}, artifact_retention=duration, audit_retention=10)
    with pytest.raises(ValueError):
        ResearchStore({}, artifact_retention=10, audit_retention=duration)
