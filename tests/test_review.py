from dataclasses import replace

import pytest

from medcontrol.review import Case, Feedback, allocate, fit, benchmark


def panel():
    return [Case(key=str(i), prediction=i%2, monitor=1, uncertainty=i/4,
                 severity=i, cost=1+i%2) for i in range(4)]


def test_budget_and_capacity():
    queue = allocate(panel(), "uncertainty", 3, capacities=[1, 1])
    assert [a.key for a in queue] == ["3", "2"]
    assert {a.reviewer for a in queue} == {0, 1}
    assert allocate(panel(), "random", 0) == []
    with pytest.raises(ValueError):
        allocate(panel(), "learned", 4)
    with pytest.raises(ValueError):
        allocate(panel(), "random", -1)
    with pytest.raises(ValueError):
        replace(panel()[0], cost=0)


def test_separated_outcomes():
    dev = [replace(c, key="dev"+c.key) for c in panel()]
    history = fit(dev, {c.key: 0 for c in dev})
    truth = {c.key: 0 for c in panel()}
    with pytest.raises(ValueError):
        allocate(dev, "correlation", 3, history=history)
    a = benchmark(panel(), truth, [0, 3], history=history, seed=2)
    b = benchmark(panel(), truth, [0, 3], history=history, seed=2)
    for x, y in zip(a,b):
        assert x["elapsed_s"] >= 0 and x.pop("elapsed_s") >= 0
        y.pop("elapsed_s")
        assert x == y
        assert x["cost"] <= x["budget"]
        if x["budget"] == 0:
            assert x["residual_risk"] == .5


def test_feedback():
    with pytest.raises(ValueError):
        Feedback(key="demo", action="correct", duration_s=1)
    with pytest.raises(ValueError):
        Feedback(key="demo", action="reject", correction=0, duration_s=3)
    assert Feedback(key="demo", action="correct", correction=1, reason="demo", duration_s=2).correction == 1


def test_workspace():
    from medcontrol.adapters import load
    from medcontrol.review.workspace import Workspace
    data = load("examples/predictions.csv")
    old = data.manifest
    session = Workspace(data, "target", "a", "b", 1)
    item = session.next_case()
    assert "reference_label" not in item and item["prediction"] != item["monitor"]
    feedback = Feedback(key=item["key"], duration_s=2, action="reject")
    session.record(feedback)
    assert data.manifest == old and session.next_case() is None
    assert "reject" in session.export()
    with pytest.raises(ValueError):
        session.record(feedback)
