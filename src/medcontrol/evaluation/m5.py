"""Prespecified synthetic comparisons for M5 oversight and shift research."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Annotated, Self
import json

import numpy as np
from pydantic import Field, model_validator

from ..core.schemas import Label, Name, Prediction, Record, Unit
from ..core.paired_counts import paired_dependence
from ..reliability import classify, _calibration
from ..review import Case, POLICIES, allocate, fit
from ..review.advanced import ReviewerProfile, RiskEstimate, allocate_cost_aware, fit_logistic
from ..robustness import detection, drift, shift
from ..statistics import bootstrap_mean


Positive = Annotated[int, Field(strict=True, gt=0)]
PositiveFloat = Annotated[float, Field(gt=0, strict=True)]
FEATURE_SETS = {
    "intercept": (),
    "uncertainty": ("uncertainty",),
    "disagreement": ("uncertainty", "disagreement"),
    "full": ("uncertainty", "disagreement", "shift"),
}


class Scenario(Record):
    name: Name
    quality_beta: tuple[PositiveFloat, PositiveFloat]
    prevalence: tuple[Unit, Unit, Unit]
    error_offset: Unit
    shared_error: Unit
    confidence_scale: PositiveFloat

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if abs(sum(self.prevalence)-1) > 1e-10:
            raise ValueError("class probabilities must sum to one")
        return self


class Study(Record):
    study: Name
    seeds: dict[str, Label]
    cases_per_batch: Positive
    development_batches: Positive
    development_folds: Positive
    test_batches: Positive
    calibration_windows: Positive
    trajectories: Positive
    windows_per_trajectory: Positive
    change_window: Positive
    budgets: tuple[Label, ...]
    reviewers: tuple[ReviewerProfile, ...]
    reviewer_sensitivity_profile: tuple[ReviewerProfile, ...]
    regularization: PositiveFloat
    bootstrap_resamples: Positive
    alarm_quantile: Annotated[float, Field(gt=0, lt=1)]
    psi_cuts: tuple[Unit, ...]
    scenarios: tuple[Scenario, ...]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (set(self.seeds) != {"development", "threshold", "test", "trajectory", "policy", "bootstrap"}
                or len(set(self.seeds.values())) != 6):
            raise ValueError("six distinct named streams required")
        if not 2 <= self.development_folds <= self.development_batches:
            raise ValueError("invalid grouped development folds")
        if self.change_window >= self.windows_per_trajectory or not self.budgets:
            raise ValueError("invalid windows or budgets")
        if len(set(self.budgets)) != len(self.budgets):
            raise ValueError("duplicate budget")
        if (not self.scenarios or self.scenarios[0].name != "stationary"
                or len({s.name for s in self.scenarios}) != len(self.scenarios)):
            raise ValueError("unique scenarios with stationary first required")
        if not self.psi_cuts or list(self.psi_cuts) != sorted(set(self.psi_cuts)):
            raise ValueError("strictly increasing PSI cuts required")
        for profiles in (self.reviewers, self.reviewer_sensitivity_profile):
            if not profiles or len({r.name for r in profiles}) != len(profiles):
                raise ValueError("unique reviewers required")
        if [(r.name, r.capacity) for r in self.reviewers] != [
                (r.name, r.capacity) for r in self.reviewer_sensitivity_profile]:
            raise ValueError("sensitivity profile must preserve names and capacities")
        return self


@dataclass(frozen=True)
class Panel:
    cases: tuple[Case, ...]
    references: dict[str, int]
    quality: np.ndarray


def generate(scenario: Scenario, seed: int, n: int, prefix: str) -> Panel:
    """Draw public features and private outcomes on a distinct synthetic panel."""
    rng = np.random.default_rng(seed)
    quality = rng.beta(*scenario.quality_beta, size=n)
    truth = rng.choice(3, size=n, p=scenario.prevalence)
    uncertainty = np.clip((.12+.6*(1-quality)+.12*rng.normal(size=n))
                          * scenario.confidence_scale, 0, 1)
    draft_rate = np.clip(.06+.42*(1-quality)+.08*(truth==2)+scenario.error_offset, 0, 1)
    monitor_rate = np.clip(.04+.34*(1-quality)+.06*(truth==2)+scenario.error_offset, 0, 1)
    shared = rng.random(n) < scenario.shared_error
    draw = rng.random(n)
    first_wrong = draw < draft_rate
    second_wrong = np.where(shared, draw, rng.random(n)) < monitor_rate
    draft = (truth + first_wrong*rng.integers(1, 3, n)) % 3
    monitor = (truth + second_wrong*rng.integers(1, 3, n)) % 3
    cases = tuple(Case(
        key=f"{prefix}-{i}", prediction=int(draft[i]), monitor=int(monitor[i]),
        uncertainty=float(uncertainty[i]), severity=1+int(draft[i]==2),
        cost=1+int(quality[i]<.5)+int(quality[i]<.25), shift=float(1-quality[i]),
    ) for i in range(n))
    return Panel(cases, {c.key:int(t) for c,t in zip(cases, truth)}, quality)


def _panels(scenario, seed, count, n, prefix):
    rng = np.random.default_rng(seed)
    return [generate(scenario, int(value), n, f"{prefix}-{i}")
            for i, value in enumerate(rng.integers(0, 2**63-1, count))]


def _combine(panels):
    cases = [c for panel in panels for c in panel.cases]
    refs = {k:v for panel in panels for k,v in panel.references.items()}
    if len(cases) != len(refs):
        raise ValueError("duplicate case across panels")
    return cases, refs


def _four_cell(history, cases):
    if history.keys.intersection(c.key for c in cases):
        raise ValueError("development and evaluation cases overlap")
    return tuple(RiskEstimate(key=c.key, p_error=float(history.rates.get(c.cell, (.5,.5))[0]),
                              p_joint=float(history.rates.get(c.cell, (.5,.5))[1]))
                 for c in cases)


def _score_predictions(estimates, cases, references):
    error = np.array([c.prediction != references[c.key] for c in cases])
    joint = error & np.array([c.monitor != references[c.key] for c in cases])
    result = {}
    for label, y, p in (("error",error,[r.p_error for r in estimates]),
                         ("joint",joint,[r.p_joint for r in estimates])):
        p = np.asarray(p)
        q = np.clip(p, 1e-12, 1-1e-12)
        result[label+"_brier"] = float(np.mean((p-y)**2))
        result[label+"_log_loss"] = float(-np.mean(y*np.log(q)+(~y)*np.log(1-q)))
        result[label+"_ece"] = _calibration(p,y,10)[1]
    return result


def _grouped_cv(dev, plan):
    results = []
    for fold in range(plan.development_folds):
        train, labels = _combine([p for i,p in enumerate(dev) if i % plan.development_folds != fold])
        held, truth = _combine([p for i,p in enumerate(dev) if i % plan.development_folds == fold])
        for label, features in FEATURE_SETS.items():
            model = fit_logistic(train, labels, features=features, regularization=plan.regularization)
            results.append(dict(fold=fold, model=label, patients=len(held),
                                **_score_predictions(model.predict(held), held, truth)))
        results.append(dict(fold=fold, model="four_cell", patients=len(held),
                            **_score_predictions(_four_cell(fit(train, labels), held), held, truth)))
    return results


def evaluate_assignments(panel: Panel, assignments: list[tuple[str,str]], reviewers, budget: int) -> dict:
    """Evaluate an immutable routing decision using evaluator-only test references."""
    lookup = {c.key:c for c in panel.cases}
    profiles = {r.name:r for r in reviewers}
    if len({k for k,_ in assignments}) != len(assignments):
        raise ValueError("case assigned more than once")
    used = defaultdict(int)
    wrong = {c.key:c.prediction != panel.references[c.key] for c in panel.cases}
    initial = sum(wrong.values())
    cost = corrections = induced = unnecessary = 0
    for key, name in assignments:
        case, reviewer = lookup[key], profiles[name]
        used[name] += 1
        cost += case.cost
        if wrong[key]:
            corrections += reviewer.sensitivity
        else:
            induced += reviewer.induced
            unnecessary += 1
    if cost > budget or any(used[name] > profiles[name].capacity for name in used):
        raise ValueError("allocation violates budget or reviewer capacity")
    alerts = [c for c in panel.cases if c.prediction != c.monitor]
    n = len(panel.cases)
    return dict(residual_risk=(initial-corrections+induced)/n, cost=cost,
                coverage=1-len(assignments)/n, reviewed=len(assignments),
                expected_induced_errors=induced, expected_corrections=corrections,
                net_per_cost=(corrections-induced)/cost if cost else None,
                unnecessary_review_rate=unnecessary/len(assignments) if assignments else None,
                false_alert_rate=sum(not wrong[c.key] for c in alerts)/len(alerts) if alerts else None)


def route_panel(cases, history, fitted, reviewers, budget, seed):
    """Route public cases only. The caller separately evaluates assignments."""
    cases = list(cases)
    results = {}
    for policy in POLICIES:
        start = perf_counter()
        queue = allocate(cases, policy, budget, seed=seed,
                         capacities=[r.capacity for r in reviewers], history=history)
        results["legacy_"+policy] = ([(a.key,reviewers[a.reviewer].name) for a in queue],
                                     perf_counter()-start)
    estimates = {"four_cell":_four_cell(history, cases),
                 **{name:model.predict(cases) for name,model in fitted.items()}}
    for name, risk in estimates.items():
        for method in ("greedy", "milp"):
            start = perf_counter()
            queue = allocate_cost_aware(cases, risk, reviewers, budget, method=method)
            results[name+"_"+method] = ([(a.key,a.reviewer) for a in queue], perf_counter()-start)
    for label, method, weighted in (("full_joint_greedy","joint_greedy",False),
                                     ("full_severity_greedy","greedy",True),
                                     ("full_severity_milp","milp",True)):
        start = perf_counter()
        queue = allocate_cost_aware(cases, estimates["full"], reviewers, budget,
                                    method=method,severity_weighted=weighted)
        results[label] = ([(a.key,a.reviewer) for a in queue],perf_counter()-start)
    return results


def _summarize(records, plan):
    grouped = defaultdict(list)
    for row in records:
        grouped[row["scenario"],row["profile"],row["budget"],row["policy"]].append(row)
    results = []
    for (scenario, profile, budget, policy), rows in grouped.items():
        def metric(name):
            values = [r[name] for r in rows if r[name] is not None]
            return float(np.mean(values)) if values else None
        risks = np.array([r["residual_risk"] for r in rows])
        result = dict(scenario=scenario, profile=profile, budget=budget, policy=policy,
                      batches=len(rows), **{k:metric(k) for k in (
                          "residual_risk","cost","coverage","reviewed","expected_induced_errors",
                          "expected_corrections","net_per_cost","unnecessary_review_rate",
                          "false_alert_rate","elapsed_s")})
        comparators = {"versus_random":"legacy_random"}
        if policy.endswith("_milp"):
            comparators["versus_matched_greedy"] = policy.removesuffix("_milp")+"_greedy"
        for label, comparator in comparators.items():
            other = grouped[scenario,profile,budget,comparator]
            diff = risks-np.array([r["residual_risk"] for r in other])
            result[label] = float(diff.mean())
            result[label+"_ci95"] = (bootstrap_mean(diff,plan.seeds["bootstrap"],
                                                    resamples=plan.bootstrap_resamples)
                                      if len(diff)>1 else None)
        results.append(result)
    return results


def _observables(panel):
    return panel.quality, [c.uncertainty for c in panel.cases]


def _scores(reference, panel, cuts):
    quality, uncertainty = _observables(panel)
    return {"quality_wasserstein":shift(reference[0], quality, cuts)["wasserstein"],
            "uncertainty_psi":shift(reference[1], uncertainty, cuts)["psi"]}


def _trajectory_results(plan, dev):
    stable = plan.scenarios[0]
    reference = (np.concatenate([p.quality for p in dev]),
                 [c.uncertainty for p in dev for c in p.cases])
    calibration = _panels(stable, plan.seeds["threshold"], plan.calibration_windows,
                          plan.cases_per_batch, "threshold")
    null_scores = [_scores(reference,p,plan.psi_cuts) for p in calibration]
    thresholds = {k:float(np.nextafter(np.quantile([r[k] for r in null_scores],
                               plan.alarm_quantile,method="higher"), np.inf))
                  for k in null_scores[0]}
    rng = np.random.default_rng(plan.seeds["trajectory"])
    results = []
    for scenario in plan.scenarios:
        observations = defaultdict(list)
        for i in range(plan.trajectories):
            windows = [generate(stable if j<plan.change_window else scenario,
                                int(rng.integers(0,2**63-1)),plan.cases_per_batch,
                                f"trajectory-{scenario.name}-{i}-{j}")
                       for j in range(plan.windows_per_trajectory)]
            scores = [_scores(reference,p,plan.psi_cuts) for p in windows]
            for name, threshold in thresholds.items():
                values = np.array([r[name] for r in scores])
                alarm = values >= threshold
                if scenario.name == "stationary":
                    observations[name].append(dict(false_alarm_rate=float(alarm.mean()),
                                                    any_alarm=bool(alarm.any()), delay=None))
                else:
                    observations[name].append(detection(values,plan.change_window,threshold))
        for name, records in observations.items():
            delays = [r["delay"] for r in records if r["delay"] is not None]
            stationary = scenario.name == "stationary"
            results.append(dict(scenario=scenario.name, detector=name, threshold=thresholds[name],
                                trajectories=len(records),
                                false_alarm_rate=float(np.mean([r["false_alarm_rate"] for r in records])),
                                null_any_alarm=float(np.mean([r["any_alarm"] for r in records])) if stationary else None,
                                detected=None if stationary else len(delays),
                                missed=None if stationary else len(records)-len(delays),
                                mean_delay=float(np.mean(delays)) if delays else None))
    return results


def _panel_metrics(panels):
    cases, refs = _combine(panels)
    rows = []
    for c in cases:
        probabilities = [c.uncertainty/3]*3
        probabilities[c.prediction] = 1-2*c.uncertainty/3
        rows.append(Prediction(case_id=c.key, task="toy", agent_id="draft",
                               model_version="synthetic", n_classes=3, prediction=c.prediction,
                               reference_label=refs[c.key], probabilities=probabilities))
    values = classify(rows)
    a = np.array([c.prediction!=refs[c.key] for c in cases])
    b = np.array([c.monitor!=refs[c.key] for c in cases])
    dep = paired_dependence(tuple(int(v.sum()) for v in (~a&~b,~a&b,a&~b,a&b)))
    return {k:values[k] for k in ("error_rate","balanced_accuracy","ece","brier_score")} | {
        "error_overlap":dep["jaccard"],"joint_error":dep["joint_error"],"phi":dep["phi"],
        "prevalence":[sum(y==k for y in refs.values())/len(refs) for k in range(3)],
        "mean_quality":float(np.concatenate([p.quality for p in panels]).mean()),
        "mean_uncertainty":float(np.mean([c.uncertainty for c in cases]))}


def run_study(plan: Study) -> dict:
    plan = Study.model_validate(plan)
    stable = plan.scenarios[0]
    dev = _panels(stable,plan.seeds["development"],plan.development_batches,
                  plan.cases_per_batch,"development")
    cases, labels = _combine(dev)
    cv = _grouped_cv(dev,plan)
    history = fit(cases,labels)
    fitted = {name:fit_logistic(cases,labels,features=features,regularization=plan.regularization)
              for name,features in FEATURE_SETS.items()}
    rng = np.random.default_rng(plan.seeds["test"])
    records, metrics = [], {}
    for scenario in plan.scenarios:
        panels = _panels(scenario,int(rng.integers(0,2**63-1)),plan.test_batches,
                         plan.cases_per_batch, f"test-{scenario.name}")
        metrics[scenario.name] = _panel_metrics(panels)
        for i,panel in enumerate(panels):
            for profile, reviewers, budgets in (
                ("primary",plan.reviewers,plan.budgets),
                ("lower_sensitivity",plan.reviewer_sensitivity_profile,
                 (min(plan.budgets,key=lambda b:abs(b-16)),)),
            ):
                for budget in budgets:
                    routes = route_panel(panel.cases,history,fitted,reviewers,budget,plan.seeds["policy"]+i)
                    for policy,(assignments,elapsed) in routes.items():
                        records.append(dict(scenario=scenario.name,profile=profile,budget=budget,
                                            batch=i,policy=policy,elapsed_s=elapsed,
                                            **evaluate_assignments(panel,assignments,reviewers,budget)))
    base = metrics[stable.name]
    differences = {k:drift(base,v) for k,v in metrics.items()}
    for k,v in metrics.items():
        differences[k]["balanced_accuracy"] = (v["balanced_accuracy"]-base["balanced_accuracy"]
                                               if None not in (v["balanced_accuracy"],base["balanced_accuracy"]) else None)
        differences[k]["phi"] = (v["phi"]-base["phi"]
                                  if None not in (v["phi"],base["phi"]) else None)
    return dict(study=plan.study, config=plan.model_dump(mode="json"),
                config_sha256=sha256(json.dumps(plan.model_dump(mode="json"),sort_keys=True).encode()).hexdigest(),
                development_cv=cv, runs=records, summary=_summarize(records,plan),
                scenario_metrics=metrics, drift=differences,
                detection=_trajectory_results(plan,dev))


def load_study(path: str | Path) -> Study:
    return Study.model_validate_json(Path(path).read_bytes())


def verify_study_lock(config_path: str | Path, lock_path: str | Path) -> None:
    """Verify the new study manifest without changing the historical locks."""
    root = Path(lock_path).resolve().parent.parent
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    if lock.get("version") != 1 or not isinstance(lock.get("files"),dict):
        raise ValueError("invalid M5 lock")
    config = Path(config_path).resolve()
    if not config.is_relative_to(root) or config.relative_to(root).as_posix() not in lock["files"]:
        raise ValueError("study configuration not present in lock")
    for name,digest in lock["files"].items():
        path = (root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("invalid locked study path")
        actual = sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        if actual != digest:
            raise ValueError(f"locked M5 study file changed: {name}")
