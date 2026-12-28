"""Development-only risk fitting and cost-aware synthetic review allocation."""
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Annotated, Literal, Self

import numpy as np
from pydantic import Field, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp, minimize
from scipy.sparse import coo_matrix
from scipy.special import expit

from ..core.schemas import Name, Record, Unit
from ..oversight import expected_gain
from . import Case


Feature = Literal["uncertainty", "disagreement", "shift"]
FEATURES: tuple[Feature, ...] = ("uncertainty", "disagreement", "shift")
# Integer cost units are represented exactly by the solver's doubles.
MAX_UNITS = 2**31 - 1
NonnegativeUnits = Annotated[int, Field(strict=True, ge=0, le=MAX_UNITS)]


class RiskEstimate(Record):
    key: Name
    p_error: Unit
    p_joint: Unit

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.p_joint > self.p_error:
            raise ValueError("joint error probability exceeds first error probability")
        return self


def _design(cases: Sequence[Case], features: tuple[Feature, ...]) -> np.ndarray:
    columns = {
        "uncertainty": [c.uncertainty for c in cases],
        "disagreement": [float(c.prediction != c.monitor) for c in cases],
        "shift": [c.shift for c in cases],
    }
    return np.column_stack([np.ones(len(cases)), *(columns[f] for f in features)])


class LogisticHistory(Record):
    """Fitted conditional frequencies from development data, for synthetic study."""
    keys: frozenset[Name]
    features: tuple[Feature, ...]
    regularization: Annotated[float, Field(gt=0)]
    error_coefficients: tuple[float, ...]
    conditional_joint_coefficients: tuple[float, ...]

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if not self.keys or len(set(self.features)) != len(self.features):
            raise ValueError("require development keys and unique features")
        if any(len(values) != len(self.features) + 1 for values in
               (self.error_coefficients, self.conditional_joint_coefficients)):
            raise ValueError("coefficient vector does not match features")
        return self

    def predict(self, cases: Sequence[Case]) -> tuple[RiskEstimate, ...]:
        """Estimate first and joint error probabilities from public signals alone."""
        _unique_cases(cases)
        if self.keys.intersection(case.key for case in cases):
            raise ValueError("development and evaluation cases overlap")
        x = _design(cases, self.features)
        first = expit(x @ self.error_coefficients)
        disagrees = np.array([c.prediction != c.monitor for c in cases], dtype=bool)
        joint = np.where(disagrees, first * expit(x @ self.conditional_joint_coefficients), first)
        return tuple(RiskEstimate(key=case.key, p_error=float(a), p_joint=float(b))
                     for case, a, b in zip(cases, first, joint))


def _unique_cases(cases: Sequence[Case]) -> None:
    if len({c.key for c in cases}) != len(cases):
        raise ValueError("duplicate case key")


def _fit_binary(x: np.ndarray, y: np.ndarray, regularization: float) -> tuple[float, ...]:
    # Two intercept-only pseudo-observations ensure a finite fit even for an
    # empty or constant outcome subset. The slopes receive a ridge penalty.
    def objective(beta):
        logits = x @ beta
        loss = (np.logaddexp(0, np.where(y, -logits, logits)).sum()
                + np.logaddexp(0, beta[0]) + np.logaddexp(0, -beta[0])
                + regularization * (beta[1:] @ beta[1:]) / 2)
        gradient = x.T @ (expit(logits) - y)
        gradient[0] += 2 * expit(beta[0]) - 1
        gradient[1:] += regularization * beta[1:]
        return float(loss), gradient

    result = minimize(objective, np.zeros(x.shape[1]), method="L-BFGS-B", jac=True)
    if not result.success or not np.isfinite(result.x).all():
        raise RuntimeError("development logistic fit failed")
    return tuple(float(value) for value in result.x)


def fit_logistic(cases: Sequence[Case], references: Mapping[str, int], *,
                 features: Sequence[Feature] = FEATURES,
                 regularization: float = 1.0) -> LogisticHistory:
    """Fit first error and conditional second error on development cases only.

    Joint errors equal first errors on agreement. On disagreement, the joint
    probability is the first-error probability times the fitted conditional
    probability of a second error on a disagreeing, first-wrong case. This is
    suitable for multiclass cases; Case does not carry the class count needed
    to force joint errors to zero on binary disagreement. A feature-free model
    gives an add-one smoothed intercept comparator.
    """
    _unique_cases(cases)
    if (not cases or set(references) != {case.key for case in cases}
            or any(type(y) is not int or y < 0 for y in references.values())):
        raise ValueError("complete development references required")
    features = tuple(features)
    if len(set(features)) != len(features) or any(f not in FEATURES for f in features):
        raise ValueError("unsupported or repeated feature")
    if (type(regularization) not in (int, float) or not math.isfinite(regularization)
            or regularization <= 0):
        raise ValueError("positive finite regularization required")
    # Sort for deterministic optimization independent of row order.
    cases = sorted(cases, key=lambda case: case.key)
    x = _design(cases, features)
    first_wrong = np.array([c.prediction != references[c.key] for c in cases], dtype=bool)
    second_wrong = np.array([c.monitor != references[c.key] for c in cases], dtype=bool)
    disagree_wrong = first_wrong & np.array([c.prediction != c.monitor for c in cases])
    return LogisticHistory(
        keys=frozenset(c.key for c in cases), features=features, regularization=regularization,
        error_coefficients=_fit_binary(x, first_wrong, regularization),
        conditional_joint_coefficients=_fit_binary(x[disagree_wrong], second_wrong[disagree_wrong],
                                                   regularization),
    )


class ReviewerProfile(Record):
    name: Name
    sensitivity: Unit
    induced: Unit
    capacity: NonnegativeUnits


class ReviewAssignment(Record):
    key: Name
    reviewer: Name
    cost: Annotated[int, Field(strict=True, gt=0, le=MAX_UNITS)]
    expected_gain: float
    objective_gain: float


def _assignments(cases: Sequence[Case], estimates: Sequence[RiskEstimate],
                 reviewers: Sequence[ReviewerProfile],
                 severity_weighted: bool, rank_joint: bool = False) -> tuple[ReviewAssignment, ...]:
    _unique_cases(cases)
    rates = {risk.key: RiskEstimate.model_validate(risk) for risk in estimates}
    if len(rates) != len(estimates) or rates.keys() != {c.key for c in cases}:
        raise ValueError("one risk estimate per case required")
    if len({reviewer.name for reviewer in reviewers}) != len(reviewers):
        raise ValueError("duplicate reviewer name")
    pairs = []
    for case in sorted(cases, key=lambda c: c.key):
        if (type(case.cost) not in (int, float) or not 1 <= case.cost <= MAX_UNITS
                or case.cost != int(case.cost)):
            raise ValueError("case cost must be a positive integer number of units")
        p = rates[case.key].p_error
        for reviewer in sorted(reviewers, key=lambda r: r.name):
            gain = float(expected_gain(p, reviewer.sensitivity, reviewer.induced))
            objective = rates[case.key].p_joint * reviewer.sensitivity if rank_joint else gain
            if severity_weighted:
                objective *= case.severity
            if not math.isfinite(objective):
                raise ValueError("nonfinite assignment objective")
            if reviewer.capacity and gain > 0 and objective > 0:
                pairs.append(ReviewAssignment(key=case.key, reviewer=reviewer.name, cost=int(case.cost),
                                              expected_gain=gain, objective_gain=objective))
    return tuple(pairs)


def _feasible(queue: Sequence[ReviewAssignment], capacities: Mapping[str, int], budget: int) -> bool:
    used = Counter(a.reviewer for a in queue)
    return (len({a.key for a in queue}) == len(queue) and sum(a.cost for a in queue) <= budget
            and all(n <= capacities[reviewer] for reviewer, n in used.items()))


def _greedy(pairs: Sequence[ReviewAssignment], capacities: Mapping[str, int],
            budget: int) -> tuple[ReviewAssignment, ...]:
    used = Counter()
    seen = set()
    queue = []
    for assignment in sorted(pairs, key=lambda a: (-a.objective_gain / a.cost, a.key, a.reviewer)):
        if (assignment.key not in seen and assignment.cost <= budget
                and used[assignment.reviewer] < capacities[assignment.reviewer]):
            queue.append(assignment)
            seen.add(assignment.key)
            used[assignment.reviewer] += 1
            budget -= assignment.cost
    return tuple(queue)


def _optimize(pairs: Sequence[ReviewAssignment], capacities: Mapping[str, int],
              budget: int) -> tuple[ReviewAssignment, ...]:
    case_rows = {key: i for i, key in enumerate(sorted({a.key for a in pairs}))}
    reviewer_rows = {name: i + len(case_rows) for i, name in enumerate(sorted(capacities))}
    budget_row = len(case_rows) + len(reviewer_rows)
    rows, cols, values = [], [], []
    for i, a in enumerate(pairs):
        rows.extend((case_rows[a.key], reviewer_rows[a.reviewer], budget_row))
        cols.extend((i, i, i))
        values.extend((1, 1, a.cost))
    matrix = coo_matrix((values, (rows, cols)), shape=(budget_row + 1, len(pairs))).tocsc()
    upper = [1] * len(case_rows) + [capacities[r] for r in sorted(capacities)] + [budget]
    objective = np.array([a.objective_gain for a in pairs], dtype=float)
    # Normalize objective to avoid overflow with large severity weights.
    objective /= objective.max()
    result = milp(-objective, integrality=np.ones(len(pairs)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, -np.inf, upper),
                  options={"mip_rel_gap": 0.0})
    if (not result.success or result.status != 0 or result.x is None
            or not np.isfinite(result.x).all()
            or np.any((result.x < -1e-6) | (result.x > 1 + 1e-6))
            or np.any(np.abs(result.x - np.round(result.x)) > 1e-6)):
        raise RuntimeError("review allocation optimizer did not establish an integral optimum")
    queue = tuple(a for a, selected in zip(pairs, result.x) if selected > .5)
    if not _feasible(queue, capacities, budget):
        raise RuntimeError("review allocation optimizer returned an infeasible queue")
    return queue


def allocate_cost_aware(cases: Sequence[Case], estimates: Sequence[RiskEstimate],
                        reviewers: Sequence[ReviewerProfile], budget: int, *,
                        method: Literal["milp", "greedy", "joint_greedy"] = "milp",
                        severity_weighted: bool = False) -> tuple[ReviewAssignment, ...]:
    """Allocate positive expected net gains within integer budget and case capacity.

    Each case is assigned at most once. Each reviewer removes an existing error
    with their sensitivity and introduces one on a correct draft with their
    induced rate. Severity weighting changes the objective only. The MILP seeks
    a global optimum within floating-point solver tolerances. The greedy
    comparator ranks the same objective gain per cost unit. The joint_greedy
    comparator ranks estimated corrected joint failures per cost, retaining the
    positive expected net draft-error gain filter.
    """
    if type(budget) is not int or not 0 <= budget <= MAX_UNITS:
        raise ValueError("budget must be a nonnegative integer number of units")
    if method not in ("milp", "greedy", "joint_greedy") or type(severity_weighted) is not bool:
        raise ValueError("invalid allocation method or severity option")
    reviewers = tuple(ReviewerProfile.model_validate(reviewer) for reviewer in reviewers)
    pairs = tuple(a for a in _assignments(cases, estimates, reviewers, severity_weighted,
                                           rank_joint=method=="joint_greedy")
                  if a.cost <= budget)
    if not pairs:
        return ()
    capacities = {reviewer.name: reviewer.capacity for reviewer in reviewers}
    return _optimize(pairs, capacities, budget) if method == "milp" else _greedy(pairs, capacities, budget)
