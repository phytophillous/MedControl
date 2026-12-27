"""Build the single-file dashboard from saved results, the picture and the browser engine."""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import realcases as rc
from .experiments import base_condition
from .simulation import evaluate, generate

TEXT = {
    "P1": "Does the second channel help less when it shares more of the agent's errors?",
    "P1-omission": "Same question, when the errors are missed current findings",
    "P1-mismatch": "Same question, when both err but give different wrong answers",
    "S1": "Do errors do more harm when placed where the channel is weak?",
    "S2": "With 4 reviews, is pooling all alerts worse than local alerts first?",
    "S3": "Does a reviewer who shares the agent's evidence remove fewer errors? (weaker reviewer overall)",
    "X1": "With 4 reviews and an accurate channel, does more overlap lower risk?",
    "X2": "With 12 reviews and the same channel, does more overlap raise risk?",
    "X3": "Does the second channel do harm when it shares every coherent error?",
    "X4": "Same reviewer question, with average reviewer quality matched: does sharing help?",
    "X5": "Does a policy tuned at low overlap do harm at full overlap?",
    "X6": "Do shared errors do less harm when the two wrong answers differ?",
}


def payload(results: Path) -> dict:
    cmp = pd.read_csv(results / "locked_comparisons.csv").set_index("id")
    met = pd.read_csv(results / "locked_metrics.csv")
    grid = pd.read_csv(results / "stress_grid.csv", low_memory=False)
    manifest = json.loads((results / "manifest.json").read_text(encoding="utf-8"))
    cfg = json.loads((results.parent / "configs" / "locked.json").read_text(encoding="utf-8"))
    m, seed = int(cmp.loc["P1", "batches"]), cfg["seeds"]["locked"]

    def row(i, r):
        per = "net_per_review" if i in ("S3", "X4") else "risk"
        f = (lambda v: f"{100 * v:+.2f}") if per == "risk" else (lambda v: f"{v:+.3f}")
        unit = " pts" if per == "risk" else " per review"
        return dict(id=i, text=TEXT[i], est=f"{f(r.estimate)}{unit} ({f(r.boot_lo)} to {f(r.boot_hi)})",
                    exact=f(r.exact) if r.exact == r.exact else "none", verdict=r.verdict)

    cond = base_condition(cfg, cfg["families"]["locked"], overlap=cfg["overlap_low"])
    world, top = generate(cond, seed, m), 11
    hist = lambda v: (np.bincount(v, minlength=top)[:top] / m).round(5).tolist()
    errors = {n: evaluate(world, p, cfg["budget"], seed) for n, p in
              (("Random audit", "B_random"), ("Local monitor", "D_local"), ("Priority", "G_priority"))}
    dist = {"Before review": hist(errors["Priority"]["W"]), **{n: hist(c["E"]) for n, c in errors.items()}}

    ab = grid[(grid.panel == "abstention") & (grid.overlap == cfg["overlap_low"]) & (grid.protocol == "G_priority") & (grid.budget <= 24)]
    pick = lambda p, name: [round(float(met[(met.protocol == p) & (met.metric == name) & (met.overlap == h)].value.iloc[0]), 5)
                            for h in (cfg["overlap_low"], cfg["overlap_high"])]
    return dict(batches=m, seed=seed, version=manifest["lock"]["version"], comparisons=[row(i, cmp.loc[i]) for i in TEXT],
                dist=dict(x=top, series=dist),
                tradeoff={r: [[int(k), round(a, 5), round(b, 5)] for k, a, b in zip(d.budget, d.residual_risk, d.completion)]
                          for r, d in ab.groupby("release_rule")},
                metrics=[dict(protocol=p, waste=pick(p, "unnecessary_review_rate"), eff=pick(p, "net_per_review"))
                         for p in ("B_random", "D_local", "E_second", "F_pooled", "G_priority", "H_benefit", "oracle")])


MONITORS = {"mimic_nb": "Same images as the agent", "chex": "Other US hospital", "pc": "Other country"}
REAL_TEXT = {
    "R1": "Does a monitor from another country add more than one trained on the agent's own images?",
    "R2": "Does adding the monitor beat the second look alone?",
    "R3": "With reviews for 5% of cases, is pooling worse than second look first?",
    "R4": "Is an order learned from other patients better than second look first?",
    "R5": "Does the monitor's alert beat a random audit?",
}


def real_payload(root: Path, thumbs: Path) -> dict:
    """Counts for all test patients plus pictures of a random sample of 120."""
    cfg = json.loads((root / "configs/real.json").read_text(encoding="utf-8"))
    dev, test = rc.load("development", root), rc.load("test", root)
    agent, monitors = cfg["agent"], cfg["monitors"]
    r = rc.readings(test, rc.thresholds(dev, [agent, *monitors]), agent, monitors)
    info = json.loads((root / "results/real/info.json").read_text(encoding="utf-8"))
    dep = pd.read_csv(root / "results/real/dependence.csv").set_index(["split", "monitor"]).loc["test"]
    cmp = pd.read_csv(root / "results/real/comparisons.csv")
    wrong = (r["draft"] != r["truth"]).astype(int)
    out = {}
    for m in monitors:
        c = rc.cells(r, m)
        out[m] = dict(name=MONITORS[m], size=np.bincount(c, minlength=4).tolist(),
                      wrong=np.bincount(c, weights=wrong, minlength=4).astype(int).tolist(),
                      learned=info["learned_order"][m], b=round(dep.monitor_error[m], 5), j=round(dep.joint_error[m], 5),
                      same=round(dep.same_wrong_answer[m], 5), noise=round(dep.label_error_explaining_overlap[m], 5))
    f = lambda v: f"{100 * v:+.2f}"
    rows = [dict(text=REAL_TEXT[c.id[:2]], monitor=MONITORS.get(c.id[3:], ""), verdict=c.verdict,
                 est=f"{f(c.estimate)} pts ({f(c.lo)} to {f(c.hi)})") for c in cmp.itertuples()]
    picture = lambda name: base64.b64encode((thumbs / f"{name}.jpg").read_bytes()).decode()
    shown = [i for i in range(len(test)) if (thumbs / f"{test.current_image[i]}.jpg").exists()]
    cases = [dict(p=picture(test.prior_image[i]), c=picture(test.current_image[i]), t=int(r["truth"][i]),
                  d=int(r["draft"][i]), l=int(r["second_look"][i]), v=[int(r[m][i]) for m in monitors],
                  id=test.current_image[i]) for i in shown]
    return dict(n=len(test), a=round(float(wrong.mean()), 5), monitors=out, rows=rows, cases=cases)


def build(results: Path, assets: Path, target: Path) -> Path:
    uri = lambda name, mime: f"data:{mime};base64," + base64.b64encode((assets / name).read_bytes()).decode()
    html = (assets / "template.html").read_text(encoding="utf-8")
    parts = {"__FONT__": uri("figtree.woff2", "font/woff2"), "__IMAGE__": uri("background.jpg", "image/jpeg"),
             "__ENGINE__": (assets / "engine.js").read_text(encoding="utf-8"),
             "__REAL__": json.dumps(real_payload(results.parent, assets / "cases"), separators=(",", ":")),
             "__DATA__": json.dumps(payload(results), separators=(",", ":")).replace("</", "<\\/")}
    for key, value in parts.items():
        html = html.replace(key, value)
    target.write_text(html, encoding="utf-8", newline="\n")
    return target
