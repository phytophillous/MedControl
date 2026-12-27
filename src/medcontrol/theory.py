"""Exact expectations. No sampling. See docs/MATHEMATICS.md for derivations."""
from __future__ import annotations

from math import comb

from .oversight import NEVER, TABLES
from .scenarios import Condition


def _hyper(x, total, good, draws):
    if draws > total or x > good or draws - x > total - good or x < 0 or draws - x < 0:
        return 0.0
    return comb(good, x) * comb(total - good, draws - x) / comb(total, draws)


def expected_selection(cells: dict, table, budget: int) -> dict:
    """Expected reviews drawn from each group under uniform tie-breaking.

    ``cells`` maps group -> (cell index, size). Whole score levels are filled in order and
    the last one is sampled uniformly, so expectations are proportional within a level.
    """
    left, out = budget, {g: 0.0 for g in cells}
    for level in sorted({table[c] for c, n in cells.values() if n and table[c] != NEVER}, reverse=True):
        groups = [g for g, (c, n) in cells.items() if table[c] == level]
        size = sum(cells[g][1] for g in groups)
        take = min(left, size)
        for g in groups:
            out[g] = take * cells[g][1] / size
        left -= take
        if left == 0:
            break
    return out


def _signal_cells(cond: Condition, h: int, x: int) -> dict:
    """Group sizes when h inherited and x local errors are shared with the second channel."""
    distinct = cond.family == "mismatch"     # co-errors never agree, so V always fires
    nl, ni, nb = cond.n_local, cond.n_inherited, cond.n_monitor
    clean = cond.n - nl - ni
    hidden_i, hidden_l = (0, 0) if distinct else (h, x)
    return {
        "local_seen": (3, nl - hidden_l), "local_hidden": (2, hidden_l),
        "inherited_seen": (1, ni - hidden_i), "inherited_hidden": (0, hidden_i),
        "clean_flagged": (1, nb - h - x), "clean_quiet": (0, clean - (nb - h - x)),
    }


def overlap_distribution(cond: Condition):
    """Yield (probability, h, x). Weighted emergent sampling has no closed form here."""
    nl, ni, nb, e = cond.n_local, cond.n_inherited, cond.n_monitor, cond.eligible
    if cond.overlap is not None:
        if cond.pool == "clean":
            yield 1.0, cond.overlap, 0
        else:
            for x in range(min(nl, nb - cond.overlap) + 1):
                yield _hyper(x, e - ni, nl, nb - cond.overlap), cond.overlap, x
    elif cond.monitor_weight == 1.0:
        for h in range(min(ni, nb) + 1):
            for x in range(min(nl, nb - h) + 1):
                yield _hyper(h, e, ni, nb) * _hyper(x, e - ni, nl, nb - h), h, x
    else:
        raise ValueError("no closed form for weighted emergent overlap")


def exact_errors(cond: Condition, protocol, budget: int, tables: dict | None = None) -> dict:
    """Exact expected residual, corrected and induced errors and joint errors per batch."""
    table = (tables or {}).get(protocol, TABLES.get(protocol)) if isinstance(protocol, str) else protocol
    W = cond.n_local + cond.n_inherited
    out = dict(corrected=0.0, induced=0.0, reviews=0.0, wrong_reviewed=0.0, joint=0.0)
    if protocol == "oracle":
        take = min(budget, W)
        s = (cond.n_local * cond.s_local + cond.n_inherited * cond.s_inherited) / W if W else 0.0
        out.update(corrected=take * s, reviews=take, wrong_reviewed=take)
    elif table is None:
        raise ValueError(f"unknown protocol {protocol!r}")
    for prob, h, x in overlap_distribution(cond):
        if prob == 0:
            continue
        out["joint"] += prob * (h + x)
        if protocol == "oracle":
            continue
        sel = expected_selection(_signal_cells(cond, h, x), table, budget)
        loc = sel["local_seen"] + sel["local_hidden"]
        inh = sel["inherited_seen"] + sel["inherited_hidden"]
        clean = sel["clean_flagged"] + sel["clean_quiet"]
        out["corrected"] += prob * (loc * cond.s_local + inh * cond.s_inherited)
        out["induced"] += prob * clean * cond.f
        out["wrong_reviewed"] += prob * (loc + inh)
        out["reviews"] += prob * (loc + inh + clean)
    out["residual"] = W - out["corrected"] + out["induced"]
    out["residual_risk"] = out["residual"] / cond.n if cond.n else float("nan")
    return out


# Large-batch formulas for one alert channel: V = 1 exactly when agent and monitor differ.

def alert_rate(a, b, j):
    return a + b - 2 * j


def alert_precision(a, b, j):
    rate = alert_rate(a, b, j)
    return (a - j) / rate if rate > 0 else float("nan")


def captured(a, b, j, budget):
    """Share of all cases that are wrong AND reviewed at review fraction ``budget``."""
    m = alert_rate(a, b, j)
    if budget <= m:
        return budget * (a - j) / m if m > 0 else budget * j / (1 - m)
    return (a - j) + (budget - m) * j / (1 - m)


def harm_threshold(a, b):
    """Joint error above which alerts are worse than random review (needs a < 1/2)."""
    if not 0 <= a < 0.5:
        raise ValueError("defined for agent error below one half")
    return a * (1 - a - b) / (1 - 2 * a)
