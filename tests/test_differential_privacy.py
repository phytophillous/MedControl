import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from medcontrol import differential_privacy as privacy
from medcontrol.differential_privacy import PatientPair, PrivacyLedger


def patients():
    return [
        PatientPair(patient_id="LOCAL-1", first_wrong=False, second_wrong=False),
        PatientPair(patient_id="LOCAL-2", first_wrong=False, second_wrong=True),
        PatientPair(patient_id="LOCAL-3", first_wrong=True, second_wrong=False),
        PatientPair(patient_id="LOCAL-4", first_wrong=True, second_wrong=True),
        PatientPair(patient_id="LOCAL-5", first_wrong=None, second_wrong=True),
    ]


def ledger(tmp_path, budget=1_000_000):
    return PrivacyLedger(tmp_path / "ledger.sqlite", scope_id="study-1", total_microepsilon=budget)


def test_one_patient_contributes_at_most_one_cell():
    rows = patients()
    cells, _ = privacy._patient_counts(rows)
    assert cells == (1, 1, 1, 1)
    for i in range(len(rows)):
        neighbor, _ = privacy._patient_counts(rows[:i] + rows[i + 1:])
        assert sum(abs(a - b) for a, b in zip(cells, neighbor)) == (0 if i == 4 else 1)
    assert privacy._patient_counts([])[0] == (0, 0, 0, 0)
    with pytest.raises(ValueError, match="one record"):
        privacy._patient_counts([*rows, rows[0]])
    with pytest.raises(ValidationError):
        PatientPair(patient_id="invalid", first_wrong=1, second_wrong=False)


def test_persistent_budget_and_retry(tmp_path):
    pytest.importorskip("opendp")
    account = ledger(tmp_path)
    rows = patients()
    first = account.release("query-1", rows, microepsilon=400_000)
    assert first.microepsilon == 400_000 and first.delta == 0
    assert account.budget().remaining_microepsilon == 600_000
    reopened = ledger(tmp_path)
    assert reopened.release("query-1", reversed(rows), microepsilon=400_000) == first
    assert reopened.budget() == account.budget()
    with pytest.raises(ValueError, match="different inputs"):
        reopened.release("query-1", rows[:-1], microepsilon=400_000)
    with pytest.raises(ValueError, match="different inputs"):
        reopened.release("query-1", rows, microepsilon=500_000)
    with pytest.raises(ValueError, match="fixed budget"):
        ledger(tmp_path, 2_000_000)
    with pytest.raises(ValueError, match="scope"):
        PrivacyLedger(tmp_path / "ledger.sqlite", scope_id="study-2", total_microepsilon=1_000_000)
    reopened.release("query-2", [], microepsilon=600_000)
    assert reopened.budget().remaining_microepsilon == 0
    assert account.budget().spent_microepsilon == 1_000_000
    with pytest.raises(ValueError, match="exhausted"):
        account.release("query-3", rows, microepsilon=1)
    assert reopened.release("query-1", rows, microepsilon=400_000) == first


def test_existing_handle_rejects_replaced_ledger(tmp_path):
    account = ledger(tmp_path)
    path = tmp_path / "ledger.sqlite"
    path.rename(tmp_path / "old.sqlite")
    replacement = ledger(tmp_path)
    assert replacement.budget().spent_microepsilon == 0
    with pytest.raises(RuntimeError, match="ledger unavailable or changed"):
        account.budget()
    with pytest.raises(RuntimeError, match="ledger unavailable or changed"):
        account.release("query", patients(), microepsilon=1)


def test_released_statistics_depend_only_on_noisy_counts(tmp_path, monkeypatch):
    account = ledger(tmp_path)
    monkeypatch.setattr(privacy, "_mechanism", lambda epsilon: lambda cells: [-3, 5, 2, 1])
    release = account.release("query-1", patients(), microepsilon=1)
    assert release.cells == (0, 5, 2, 1)
    assert release.metrics.n == 8
    assert release.metrics.agent_error == pytest.approx(3 / 8)
    assert release.metrics.monitor_error == pytest.approx(6 / 8)
    assert release.metrics.joint_error == pytest.approx(1 / 8)
    assert release.metrics.p_monitor_given_agent == pytest.approx(1 / 3)
    assert release.metrics.p_agent_given_monitor == pytest.approx(1 / 6)
    assert release.metrics.jaccard == pytest.approx(1 / 8)
    payload = release.model_dump_json()
    assert "LOCAL-" not in payload and "fingerprint" not in payload
    assert set(json.loads(payload)) == {"scope_id", "query_id", "microepsilon", "delta", "cells", "metrics"}
    monkeypatch.setattr(privacy, "_mechanism", lambda epsilon: lambda cells: [0, -2, -3, 0])
    empty = account.release("query-2", [], microepsilon=1)
    assert empty.cells == (0, 0, 0, 0)
    assert empty.metrics.n == 0
    assert all(v is None for k, v in empty.metrics.model_dump().items() if k != "n")


def test_invalid_input_and_sampler_failure_do_not_spend(tmp_path, monkeypatch):
    account = ledger(tmp_path)
    rows = patients()
    for epsilon in (0, -1, True, 1.0, 2**63):
        with pytest.raises(ValidationError):
            account.release("query", rows, microepsilon=epsilon)
    with pytest.raises(ValueError, match="one record"):
        account.release("query", [*rows, rows[0]], microepsilon=100)
    assert account.budget().spent_microepsilon == 0

    def failure(epsilon):
        raise RuntimeError("sampler failed")

    monkeypatch.setattr(privacy, "_mechanism", failure)
    with pytest.raises(RuntimeError, match="sampler failed"):
        account.release("query", rows, microepsilon=100)
    assert account.budget().spent_microepsilon == 0
    monkeypatch.setattr(privacy, "_mechanism", lambda epsilon: lambda cells: cells)
    account.release("query", rows, microepsilon=100)
    assert account.budget().spent_microepsilon == 100


def test_concurrent_retries_and_budget_reservations(tmp_path, monkeypatch):
    account = ledger(tmp_path, budget=5)
    calls = []

    def make_sampler(epsilon):
        calls.append(epsilon)
        return lambda cells: cells

    monkeypatch.setattr(privacy, "_mechanism", make_sampler)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(account.release, "query-1", patients(), microepsilon=3)
                   for _ in range(2)]
        assert futures[0].result() == futures[1].result()
        assert calls == [3]
        futures = [pool.submit(account.release, f"query-{i}", patients(), microepsilon=2)
                   for i in (2, 3)]
        successful = [future.result() for future in futures if future.exception() is None]
        failures = [future.exception() for future in futures if future.exception() is not None]
        assert len(successful) == len(failures) == 1
        assert "exhausted" in str(failures[0])
    assert calls == [3, 2]
    assert account.budget().remaining_microepsilon == 0


@pytest.mark.parametrize("epsilon", [1, 333_333, 1_000_000, 10_000_000])
def test_opendp_integer_mechanism_and_privacy_map(epsilon):
    pytest.importorskip("opendp")
    from decimal import Decimal
    mechanism = privacy._mechanism(epsilon)
    assert Decimal.from_float(mechanism.map(1)) <= Decimal(epsilon) / 1_000_000
    sample = mechanism([0, 0, 10, 20])
    assert len(sample) == 4 and all(type(value) is int for value in sample)
