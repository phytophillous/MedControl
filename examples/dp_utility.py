"""Reproducible utility of discrete Laplace noise on synthetic error tables."""
import json

import numpy as np


def utility(seed: int = 2027, repetitions: int = 2000) -> list[dict]:
    """Simulate the noise law for public fixtures only; this RNG is not private."""
    rng = np.random.default_rng(seed)
    results = []
    for n in (20, 100, 1000):
        counts = np.array([n * 5 // 10, n * 2 // 10, n * 2 // 10, n // 10])
        for epsilon in (0.1, 0.5, 1.0, 2.0):
            probability = -np.expm1(-epsilon)
            draws = rng.geometric(probability, size=(2, repetitions, 4))
            noisy = np.maximum(0, counts + draws[0] - draws[1])
            totals = noisy.sum(axis=1)
            distortion = np.abs(noisy - counts).sum(axis=1) / n
            defined = totals > 0
            joint = noisy[defined, 3] / totals[defined]
            absolute_error = np.abs(joint - counts[3] / n)
            results.append({
                "patients": n, "epsilon": epsilon, "delta": 0,
                "repetitions": repetitions, "seed": seed,
                "median_relative_l1": float(np.median(distortion)),
                "p95_relative_l1": float(np.quantile(distortion, 0.95)),
                "median_joint_error_distortion": (
                    float(np.median(absolute_error)) if len(joint) else None),
                "undefined_joint_error_fraction": float((~defined).mean()),
            })
    return results


if __name__ == "__main__":
    print(json.dumps(utility(), indent=2, allow_nan=False))
