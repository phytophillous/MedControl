# 1.0 import surface

Static inventory of module-level definitions and public methods. Helpers are listed for migration checks only.

## __init__

Local imports: none

```python
```

## agents

Local imports: scenarios

```python
draw_agent(cond: Condition, seed: int, truth: np.ndarray)
```

## cli

Local imports: __version__, theory, dashboard, experiments, metrics, oversight, realcases, scenarios, simulation, visualization

```python
cmd_lock(a)
cmd_run(a)
cmd_verify(a)
cmd_simulate(a)
cmd_real(a)
cmd_figures(a)
cmd_dashboard(a)
main(argv=None)
```

## dashboard

Local imports: experiments, realcases, simulation

```python
payload(results: Path)
real_payload(root: Path, thumbs: Path)
build(results: Path, assets: Path, target: Path)
```

## evidence

Local imports: agents, scenarios

```python
class PublicView
    draft: np.ndarray
    summary: np.ndarray
    second: np.ndarray
    signals(self)
draw_second_channel(cond: Condition, seed: int, truth: np.ndarray, mechanism: np.ndarray)
frechet_bounds(a: float, b: float)
joint_table(a: float, b: float, joint: float)
joint_from_phi(a: float, b: float, phi: float)
dependence(a: float, b: float, joint: float)
```

## experiments

Local imports: __version__, theory, agents, evidence, metrics, reviewers, safety_gate, scenarios, simulation, statistics

```python
sha(path)
load_config(path)
fingerprint(config_path)
base_condition(cfg, default_family, **changes)
primary_effect(cfg, family, seed, batches)
exact_primary(cfg, family)
calibrate(cfg)
lock(config_path, lock_path)
verify_lock(config_path, lock_path)
run_locked(cfg, batches)
run_locked_metrics(cfg, batches)
grid_conditions(cfg)
run_grid(cfg, batches=None)
corrected_pilot(cfg)
run_gate(cfg)
example_traces(cfg)
environment()
```

## metrics

Local imports: agents, scenarios

```python
count_events(truth, draft, mechanism, alert, reviewed, final, released, budget)
check_conservation(c: dict)
ratio(num: float, den: float)
metric(counts: dict, name: str)
summarize(counts: dict)
```

## oversight

Local imports: evidence

```python
cell_index(view: PublicView)
expected_gain(p, s, f)
fit_benefit_table(view: PublicView, wrong: np.ndarray, s: float, f: float, cap: bool=False)
select(cell: np.ndarray, table, budget: int, tie: np.ndarray)
```

## realcases

Local imports: agents, evidence, experiments, oversight, reviewers, scenarios, simulation, statistics

```python
load(split: str, root='.')
thresholds(dev: pd.DataFrame, models)
change(prior, current)
readings(d: pd.DataFrame, cut: dict, agent: str, monitors)
cells(r: dict, monitor: str)
fit_order(cell, wrong, s, f)
review_share(size, table, budget: float)
risk(size, wrong, table, budget, s, f)
oracle_risk(size, wrong, budget, s)
dependence_summary(r: dict, monitor: str)
analyse(dev: pd.DataFrame, test: pd.DataFrame, cfg: dict)
controlled(test: pd.DataFrame, cfg: dict, base, batches=246, budget=8)
lock_real(root='.')
verify_real(root='.')
run_real(root='.', out='results/real')
```

## reviewers

Local imports: agents, scenarios

```python
draw_reviewer(cond: Condition, seed: int, truth, draft, mechanism)
```

## safety_gate

Local imports: scenarios

```python
class IllegalTransition
class Order
    case_id: str
    side: str
    prior_key: str
    current_key: str
    prior_day: int
    current_day: int
    prior_available: bool = True
    current_available: bool = True
class Request
    case_id: str
    side: str
    prior_key: str
    current_key: str
    label: int
    action: str = ALLOWED_ACTION
class Workflow
    state(self, case_id)
    submit(self, req: Request)
    send_to_review(self, case_id)
    release(self, case_id, label)
    hold(self, case_id, reason)
gate(order: Order, req: Request)
make_orders(n: int, prefix='S')
replay(world, reviewed: np.ndarray, batch: int=0)
gate_panel(seed: int, batches: int, n: int=40, faults_each: int=1, missing_rate: float=0.1, wrong_labels: int=4, gated: bool=True)
```

## scenarios

Local imports: none

```python
stream(seed: int, name: str)
class Condition
    n: int = 40
    truth_counts: tuple = (10, 10, 10, 10)
    n_local: int = 4
    n_inherited: int = 4
    n_monitor: int = 8
    overlap: int | None = 1
    pool: str = 'all'
    family: str = 'prior'
    placement: str = 'random'
    monitor_weight: float = 1.0
    s_local: float = 0.9
    s_inherited: float = 0.9
    f: float = 0.02
    eligible(self)
    but(self, **changes)
    to_dict(self)
draw_truth(cond: Condition, seed: int, batches: int)
smallest(keys: np.ndarray, count: int)
```

## simulation

Local imports: agents, evidence, metrics, oversight, reviewers, scenarios

```python
class World
    view: PublicView
    truth: np.ndarray
    mechanism: np.ndarray
    monitor_wrong: np.ndarray
    if_reviewed: np.ndarray
    tie: np.ndarray
generate(cond: Condition, seed: int, batches: int)
fit_benefit(cond: Condition, seed: int, batches: int, cap: bool=False)
choose(world: World, protocol: str, budget: int, seed: int, tables: dict | None=None)
evaluate(world: World, protocol: str, budget: int, seed: int, tables: dict | None=None, release_rule: str='release')
run(cond: Condition, protocols, budget: int, seed: int, batches: int, tables=None, release_rule='release')
realized_dependence(world: World)
```

## statistics

Local imports: metrics

```python
paired_t(diff, level=0.95)
bootstrap_mean(diff, seed: int, resamples=5000, level=0.95)
bootstrap_metric(counts: dict, name: str, seed: int, resamples=5000, level=0.95)
holm(pvalues)
verdict(lo, hi, predicted_sign: int)
batches_needed(sd: float, half_width: float)
zero_event_upper(batches: int, alpha=0.05)
```

## theory

Local imports: oversight, scenarios

```python
expected_selection(cells: dict, table, budget: int)
overlap_distribution(cond: Condition)
exact_errors(cond: Condition, protocol, budget: int, tables: dict | None=None)
alert_rate(a, b, j)
alert_precision(a, b, j)
captured(a, b, j, budget)
harm_threshold(a, b)
```

## visualization

Local imports: none

```python
framework(folder)
dependence(g, folder)
budget(g, folder)
protocols(m, folder)
reviewers(g, folder)
mechanisms(g, folder)
flagship(g, folder)
tradeoff(g, folder)
real_cases(real, folder)
make_all(results: Path, folder: Path)
```
