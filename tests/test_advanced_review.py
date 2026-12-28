import itertools
from dataclasses import replace
from types import SimpleNamespace

import pytest

from medcontrol.review import Case
from medcontrol.review import advanced
from medcontrol.review.advanced import (
    ReviewerProfile, RiskEstimate, allocate_cost_aware, fit_logistic,
)


def test_logistic_development_separation_and_ablation():
    dev = [
        Case("d1", 0, 0, .1),
        Case("d2", 0, 1, .2, shift=.1),
        Case("d3", 1, 0, .8, shift=.8),
        Case("d4", 1, 2, .9, shift=.9),
    ]
    refs = {c.key: 0 for c in dev}
    fitted = fit_logistic(dev, refs)
    assert fitted == fit_logistic(list(reversed(dev)), refs)
    with pytest.raises(ValueError, match="overlap"):
        fitted.predict(dev)
    test = [replace(c, key="test" + c.key) for c in dev]
    risk = fitted.predict(test)
    assert all(0 <= r.p_joint <= r.p_error <= 1 for r in risk)
    assert risk[0].p_joint == risk[0].p_error
    assert risk[0].p_error < risk[-1].p_error
    intercept = fit_logistic(dev, refs, features=())
    a, b, _, _ = intercept.predict(test)
    assert a.p_error == pytest.approx(.5)
    assert b.p_error == pytest.approx(.5)
    assert b.p_joint == pytest.approx(.25)
    assert fitted.predict([]) == ()
    with pytest.raises(ValueError):
        fit_logistic(dev, refs, features=("uncertainty", "uncertainty"))
    with pytest.raises(ValueError):
        fit_logistic(dev, refs, regularization=0)
    with pytest.raises(ValueError):
        fit_logistic(dev, {"d1": 0})


@pytest.mark.parametrize("wrong", [False, True])
def test_constant_and_single_case_fit(wrong):
    dev = [Case("d1", 0, 1, .5)]
    history = fit_logistic(dev, {"d1": 2 if wrong else 0}, features=())
    predicted = history.predict([Case("test", 0, 1, .8)])[0]
    assert predicted.p_error == pytest.approx((int(wrong) + 1) / 3, abs=1e-5)
    conditional = 2/3 if wrong else .5
    assert predicted.p_joint == pytest.approx(predicted.p_error * conditional, abs=1e-5)


def estimates(cases, values):
    return [RiskEstimate(key=c.key, p_error=p, p_joint=p/2) for c, p in zip(cases, values)]


def test_cost_aware_optimizer_beats_greedy_counterexample():
    cases = [Case("a", 0, 1, .5, cost=3), Case("b", 0, 1, .5, cost=2),
             Case("c", 0, 1, .5, cost=2)]
    risks = estimates(cases, [.8, .5, .5])
    reviewers = [ReviewerProfile(name="expert", sensitivity=1, induced=0, capacity=3)]
    greedy = allocate_cost_aware(cases, risks, reviewers, 4, method="greedy")
    optimal = allocate_cost_aware(cases, risks, reviewers, 4)
    assert [a.key for a in greedy] == ["a"]
    assert {a.key for a in optimal} == {"b", "c"}
    assert sum(a.objective_gain for a in optimal) == 1


@pytest.mark.parametrize("weighted", [False, True])
def test_heterogeneous_reviewer_assignment_matches_exhaustive_search(weighted):
    cases = [Case("a", 0, 1, .5, cost=3, severity=2), Case("b", 0, 1, .5, cost=2),
             Case("c", 0, 1, .5, cost=1, severity=3), Case("d", 0, 1, .5, cost=1)]
    risks = estimates(cases, [.9, .8, .5, .05])
    reviewers = [ReviewerProfile(name="expert", sensitivity=.95, induced=.02, capacity=1),
                 ReviewerProfile(name="junior", sensitivity=.6, induced=.2, capacity=2)]
    budget = 4
    queue = allocate_cost_aware(cases, risks, reviewers, budget, severity_weighted=weighted)
    objective = sum(a.objective_gain for a in queue)
    exhaustive = []
    for assignment in itertools.product(range(-1, len(reviewers)), repeat=len(cases)):
        if sum(c.cost for c, r in zip(cases, assignment) if r >= 0) > budget:
            continue
        if any(assignment.count(r) > profile.capacity for r, profile in enumerate(reviewers)):
            continue
        gain = 0
        for c, risk, r in zip(cases, risks, assignment):
            if r >= 0:
                profile = reviewers[r]
                gain += (risk.p_error * profile.sensitivity - (1-risk.p_error) * profile.induced) * (
                    c.severity if weighted else 1)
        exhaustive.append(gain)
    assert objective == pytest.approx(max(exhaustive))
    assert len({a.key for a in queue}) == len(queue)
    assert sum(a.cost for a in queue) <= budget
    assert all(a.expected_gain > 0 for a in queue)
    for reviewer in reviewers:
        assert sum(a.reviewer == reviewer.name for a in queue) <= reviewer.capacity
    assert queue == allocate_cost_aware(list(reversed(cases)), risks, list(reversed(reviewers)),
                                       budget, severity_weighted=weighted)
    assert objective >= sum(a.objective_gain for a in allocate_cost_aware(
        cases, risks, reviewers, budget, method="greedy", severity_weighted=weighted))


def test_allocation_validation_and_failure(monkeypatch):
    cases = [Case("a", 0, 1, .5)]
    risks = estimates(cases, [.2])
    reviewers = [ReviewerProfile(name="reviewer", sensitivity=.6, induced=.9, capacity=1)]
    assert allocate_cost_aware(cases, risks, reviewers, 1) == ()
    assert allocate_cost_aware(cases, risks, reviewers, 0) == ()
    with pytest.raises(ValueError):
        allocate_cost_aware(cases, risks, reviewers, 1.5)
    with pytest.raises(ValueError):
        allocate_cost_aware([replace(cases[0], cost=1.5)], risks, reviewers, 3)
    with pytest.raises(ValueError):
        allocate_cost_aware(cases, [], reviewers, 1)
    with pytest.raises(ValueError):
        allocate_cost_aware(cases, risks, [*reviewers, *reviewers], 1)
    positive = [ReviewerProfile(name="reviewer", sensitivity=1, induced=0, capacity=1)]
    monkeypatch.setattr(advanced, "milp", lambda *args, **kwargs: SimpleNamespace(success=False))
    with pytest.raises(RuntimeError, match="optimizer"):
        allocate_cost_aware(cases, risks, positive, 1)
