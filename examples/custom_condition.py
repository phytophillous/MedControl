"""Compare protocols on a condition of your own, exactly and by simulation.

Run from anywhere after installing the package: python examples/custom_condition.py
"""
from medcontrol.metrics import summarize
from medcontrol.scenarios import Condition
from medcontrol.simulation import run
from medcontrol.theory import exact_errors

condition = Condition(n_local=2, n_inherited=6, n_monitor=6, overlap=5)   # counts per 40 cases
protocols = ["B_random", "D_local", "F_pooled", "G_priority"]

print("Simulated data. No clinical meaning.")
for budget in (4, 8, 12):
    counts = run(condition, protocols, budget, seed=1, batches=2000)
    for name in protocols:
        simulated = summarize(counts[name])["residual_risk"]
        exact = exact_errors(condition, name, budget)["residual_risk"]
        print(f"k={budget:<3} {name:11} simulated {simulated:.4f}  exact {exact:.4f}")
