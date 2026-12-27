"""Command line: medcontrol {lock,run,verify,simulate,real,figures,dashboard}."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import __version__, theory
from . import experiments as ex
from .oversight import TABLES
from .scenarios import FAMILIES, Condition


def _csv(df, path):
    df.to_csv(path, index=False, float_format="%.12g", lineterminator="\n")


def _json(obj, path):
    Path(path).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")


def cmd_lock(a):
    if Path(a.lock).exists() and not a.force:
        sys.exit(f"{a.lock} exists. The design is already frozen; --force starts a new lock.")
    print(json.dumps(ex.lock(a.config, a.lock)["calibration"], indent=2))


def cmd_run(a):
    record, cfg = ex.verify_lock(a.config, a.lock), ex.load_config(a.config)
    out, t0 = Path(a.out), time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    m = record["calibration"]["locked_batches"]
    timing = {}

    def step(name, fn):
        t = time.perf_counter()
        fn()
        timing[name] = round(time.perf_counter() - t, 2)
        print(f"{name:<18}{timing[name]:>8.2f} s", flush=True)

    step("pilot_corrected", lambda: _json(ex.corrected_pilot(cfg), out / "pilot_corrected.json"))
    step("locked", lambda: _csv(ex.run_locked(cfg, m), out / "locked_comparisons.csv"))
    step("locked_metrics", lambda: _csv(ex.run_locked_metrics(cfg, m), out / "locked_metrics.csv"))
    step("stress_grid", lambda: _csv(ex.run_grid(cfg), out / "stress_grid.csv"))
    step("gate_panel", lambda: _csv(ex.run_gate(cfg), out / "gate_panel.csv"))
    step("traces", lambda: (out / "example_traces.jsonl").write_text(
        "".join(json.dumps(t) + "\n" for t in ex.example_traces(cfg)), encoding="utf-8", newline="\n"))
    files = sorted(p for p in out.iterdir() if p.suffix in (".csv", ".jsonl", ".json") and p.name != "manifest.json")
    _json(dict(lock=record, environment=ex.environment(), seconds=timing,
               total_seconds=round(time.perf_counter() - t0, 2),
               outputs={p.name: ex.sha(p) for p in files}), out / "manifest.json")
    print(f"done in {time.perf_counter() - t0:.1f} s -> {out}")


def cmd_verify(a):
    """Check saved outputs against the manifest."""
    from .realcases import verify_real
    ex.verify_lock(a.config, a.lock)
    verify_real()
    man = json.loads((Path(a.out) / "manifest.json").read_text(encoding="utf-8"))
    bad = [n for n, h in man["outputs"].items() if not (Path(a.out) / n).exists() or ex.sha(Path(a.out) / n) != h]
    if bad:
        sys.exit("changed or missing outputs: " + ", ".join(bad))
    print(f"both locks and {len(man['outputs'])} outputs match the manifest")


def cmd_simulate(a):
    from .metrics import summarize
    from .simulation import evaluate, generate, realized_dependence
    cond = Condition(n_local=a.local, n_inherited=a.inherited, n_monitor=a.monitor, overlap=a.overlap,
                     s_local=a.s, s_inherited=a.s, f=a.f, family=a.family)
    w = generate(cond, a.seed, a.batches)
    dep = realized_dependence(w)
    print("Simulated data. No clinical meaning.")
    print(f"agent error {dep['agent_error']:.3f}  channel error {dep['monitor_error']:.3f}  "
          f"joint {dep['joint_error']:.4f}  phi {dep['phi']:.3f}")
    print(f"{'protocol':<14}{'risk':>9}{'exact':>9}{'detected':>10}{'net/review':>12}")
    for p in [*TABLES, "oracle"]:
        s = summarize(evaluate(w, p, a.budget, a.seed))
        print(f"{p:<14}{s['residual_risk']:>9.4f}{theory.exact_errors(cond, p, a.budget)['residual_risk']:>9.4f}"
              f"{s['detection_rate']:>10.3f}{s['net_per_review']:>12.3f}")


def cmd_real(a):
    from .realcases import run_real
    comparisons, _, dep, info = run_real(".", a.out)
    print("Real exams and real model errors. Simulated reviewer. Labels mined from reports.")
    print(dep.round(3).to_string(index=False))
    print(comparisons.drop(columns=["description", "family"]).round(4).to_string(index=False))
    print("scripted errors on real label pairs:", info["controlled"])


def cmd_figures(a):
    from .visualization import make_all
    for p in make_all(Path(a.out), Path(a.figures)):
        print(p)


def cmd_dashboard(a):
    from .dashboard import build
    path = build(Path(a.out), Path(a.assets), Path(a.html))
    print(f"{path} ({path.stat().st_size / 1e6:.1f} MB). Open it in a browser, no server needed.")


def main(argv=None):
    p = argparse.ArgumentParser(prog="medcontrol", description="Budget-constrained AI control simulations.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help):
        q = sub.add_parser(name, help=help)
        q.set_defaults(fn=fn)
        return q

    for name, fn, help in (("lock", cmd_lock, "calibrate on planning data and freeze the design"),
                           ("run", cmd_run, "run all experiments from the locked design"),
                           ("verify", cmd_verify, "check outputs against the manifest")):
        q = add(name, fn, help)
        q.add_argument("--config", default="configs/locked.json")
        q.add_argument("--lock", default="configs/LOCK.json")
        q.add_argument("--out", default="results")
        if name == "lock":
            q.add_argument("--force", action="store_true")
    q = add("simulate", cmd_simulate, "one hypothetical condition, all protocols")
    for flag, typ, default in (("local", int, 4), ("inherited", int, 4), ("monitor", int, 8), ("overlap", int, 1),
                               ("budget", int, 8), ("batches", int, 1000), ("seed", int, 1), ("s", float, 0.9), ("f", float, 0.02)):
        q.add_argument(f"--{flag}", type=typ, default=default)
    q.add_argument("--family", choices=sorted(FAMILIES), default="prior")
    q = add("real", cmd_real, "oversight of real model errors on real chest exams")
    q.add_argument("--out", default="results/real")
    q = add("figures", cmd_figures, "draw every figure from saved results")
    q.add_argument("--out", default="results")
    q.add_argument("--figures", default="figures")
    q = add("dashboard", cmd_dashboard, "build the single-file dashboard from saved results")
    q.add_argument("--out", default="results")
    q.add_argument("--assets", default="dashboard")
    q.add_argument("--html", default="dashboard/medcontrol_dashboard.html")
    a = p.parse_args(argv)
    try:
        a.fn(a)
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
