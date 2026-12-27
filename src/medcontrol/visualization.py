"""Figures, drawn only from files in results/. Each is saved as PNG and vector PDF."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

COLORS = {"B_random": "#8494a1", "D_local": "#0b3c66", "E_second": "#1c9a77", "F_pooled": "#d47a1f",
          "G_priority": "#1f87d6", "H_benefit": "#7b57c2", "oracle": "#222222"}
MARKERS = {"B_random": "x", "D_local": "s", "E_second": "^", "F_pooled": "D", "G_priority": "o", "H_benefit": "P", "oracle": "_"}
NAMES = {"B_random": "Random audit", "D_local": "Local monitor", "E_second": "Second channel", "F_pooled": "Pooled alerts",
         "G_priority": "Priority", "H_benefit": "Estimated benefit", "oracle": "Oracle bound"}
NOTE = "Simulated data. No clinical meaning."
W = 7.2


def _style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8.5, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "legend.frameon": False,
        "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": .7, "axes.edgecolor": "#44525e", "lines.linewidth": 1.5,
        "lines.markersize": 4.5, "pdf.fonttype": 42, "savefig.dpi": 300, "savefig.bbox": "tight",
    })


def _save(fig, folder, name, note=NOTE):
    fig.text(.995, -.02, note, ha="right", va="top", fontsize=7, color="#5a6872")
    out = []
    for ext in ("png", "pdf"):
        p = folder / f"{name}.{ext}"
        fig.savefig(p, metadata={"CreationDate": None} if ext == "pdf" else {"Software": None})
        out.append(p)
    plt.close(fig)
    return out


def _curve(ax, d, x, protocol, **kw):
    d = d[d.protocol == protocol].sort_values(x)
    c = COLORS[protocol]
    ax.plot(d[x], 100 * d.residual_risk, color=c, marker=MARKERS[protocol], label=NAMES[protocol], **kw)
    ax.fill_between(d[x], 100 * (d.residual_risk - 1.96 * d.risk_se), 100 * (d.residual_risk + 1.96 * d.risk_se), color=c, alpha=.18, lw=0)


def _ylab(ax):
    ax.set_ylabel("Wrong statements released (% of cases)")


def framework(folder):
    fig, ax = plt.subplots(figsize=(W, 3.7))
    ax.set(xlim=(0, 100), ylim=(0, 52))
    ax.axis("off")

    def box(x, y, w, h, title, body, fc, ec):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.4", fc=fc, ec=ec, lw=1))
        ax.text(x + w / 2, y + h - 2.1, title, ha="center", va="top", fontsize=8, fontweight="bold", color="#0d2436")
        ax.text(x + w / 2, y + h - 6.0, body, ha="center", va="top", fontsize=7.2, color="#25394a", linespacing=1.3)

    def arrow(a, b, color="#44525e", ls="-", rad=0):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, color=color, lw=1.2, ls=ls,
                                     connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1))
    blue, green, red, grey = ("#e6f1fa", "#1f87d6"), ("#e3f4ee", "#1c9a77"), ("#fbe9e4", "#c04a2b"), ("#eef1f3", "#6b7a86")
    box(0, 26, 18, 14, "Evidence", "prior and current\nexam, side,\nexam keys", *grey)
    box(24, 35, 19, 12, "Untrusted agent", "draft and\nsummary", *red)
    box(24, 15, 19, 12, "Second channel", "its own reading\nof the exams", *green)
    box(50, 24, 18, 14, "Mandatory gate", "side, exam order,\nauthorization,\nmissing evidence", *blue)
    box(74, 24, 26, 14, "Oversight protocol", "ranks cases by alert,\nsends at most k to\nreview (8 of 40)", *blue)
    box(50, 3, 18, 12, "Released", "written to a log,\nnothing acts on it", *grey)
    box(74, 3, 26, 12, "Reviewer", "fixes a wrong draft (s),\nmay break a correct one (f)", *blue)
    arrow((18, 36), (24, 40.5))
    arrow((18, 30), (24, 21.5))
    arrow((43, 40), (50, 34))
    arrow((43, 21), (50, 28))
    arrow((68, 31), (74, 31))
    arrow((87, 24), (87, 15))
    arrow((78, 24), (66, 15))
    arrow((74, 9), (68, 9))
    arrow((33, 35), (33, 27), "#c04a2b", "--")
    arrow((33, 27), (33, 35), "#c04a2b", "--")
    ax.text(34.5, 31, "shared\nerrors", color="#a83c20", fontsize=7.6, va="center", fontweight="bold")
    ax.text(0, 10, "Varied: overlap of agent\nand channel errors", fontsize=7.6, color="#a83c20", va="center", fontweight="bold")
    ax.text(0, 3, "Fixed: both error rates,\ncases, budget, reviewer", fontsize=7.6, color="#25394a", va="center")
    ax.text(50, 43, "The true label stays with the evaluator.\nNo protocol ever sees it.", fontsize=7.6, color="#25394a", va="center")
    return _save(fig, folder, "figure1_framework")


def dependence(g, folder):
    d = g[(g.panel == "budget_overlap") & (g.budget == 8)]
    fig, ax = plt.subplots(1, 3, figsize=(W, 2.9), layout="constrained")
    for p in ("D_local", "E_second", "G_priority"):
        _curve(ax[0], d, "overlap", p)
    ax[0].set_title("a  Risk at 8 reviews")
    _ylab(ax[0])
    ax[0].legend(loc="upper left", bbox_to_anchor=(0, .3))
    ax[0].set_ylim(0, 13)
    a = d[d.protocol == "D_local"].set_index("overlap").residual_risk - d[d.protocol == "G_priority"].set_index("overlap").residual_risk
    ax[1].axhline(0, color="#44525e", lw=.8)
    ax[1].bar(a.index, 100 * a, color=["#1f87d6" if v > 0 else "#c04a2b" for v in a], width=.62)
    for x, v in a.items():
        ax[1].text(x, 100 * v + (.08 if v > 0 else -.08), f"{100 * v:+.1f}", ha="center", va="bottom" if v > 0 else "top", fontsize=7.5)
    ax[1].set(title="b  Second channel gain", ylabel="Risk removed (percentage points)", ylim=(-1.4, 2.9))
    q = g[(g.panel == "monitor_quality") & (g.n_monitor == 4) & (g.protocol == "E_second")]
    for k, c, m, y in ((4, "#0b3c66", "s", 11.0), (8, "#1c9a77", "^", 6.2), (12, "#1f87d6", "o", 2.2)):
        e = q[q.budget == k].sort_values("overlap")
        ax[2].plot(e.overlap, 100 * e.residual_risk, color=c, marker=m)
        ax[2].text(1 if k != 4 else .1, 100 * float(e.residual_risk.iloc[1 if k != 4 else 0]) + (.7 if k != 12 else -1.7), f"{k} reviews", color=c, fontsize=7.5)
    ax[2].set(title="c  More accurate channel", ylim=(0, 16))
    _ylab(ax[2])
    for x in ax:
        x.set(xlabel="Shared errors (of 4 coherent)", xticks=range(5))
    return _save(fig, folder, "figure2_dependence")


def budget(g, folder):
    fig, ax = plt.subplots(1, 2, figsize=(W, 3.0), sharey=True, layout="constrained")
    for a, h, t in zip(ax, (1, 3), ("a  Low overlap (1 of 4)", "b  High overlap (3 of 4)")):
        d = g[(g.panel == "budget_overlap") & (g.overlap == h)]
        for p in ("B_random", "D_local", "E_second", "F_pooled", "G_priority", "oracle"):
            _curve(a, d, "budget", p, ls="--" if p == "oracle" else "-")
        a.set(title=t, xlabel="Reviews per batch of 40", xticks=[0, 8, 16, 24, 40], yticks=[0, 5, 10, 15, 20], ylim=(0, 21))
    _ylab(ax[0])
    ax[1].legend(loc="upper right")
    return _save(fig, folder, "figure3_budget")


def protocols(m, folder):
    order = ["B_random", "E_second", "F_pooled", "D_local", "G_priority", "H_benefit", "oracle"]
    fig, ax = plt.subplots(1, 3, figsize=(W, 2.9), sharey=True, layout="constrained")
    for a, (name, title, lab, scale) in zip(ax, (
            ("residual_risk", "a  Residual risk", "Wrong releases (% of cases)", 100),
            ("net_per_review", "b  Review efficiency", "Net errors removed per review", 1),
            ("unnecessary_review_rate", "c  Wasted reviews", "Reviews on correct drafts (%)", 100))):
        for h, dy, fill in ((1, .14, True), (3, -.14, False)):
            d = m[(m.metric == name) & (m.overlap == h)].set_index("protocol").loc[order]
            y = [len(order) - 1 - i + dy for i in range(len(order))]
            a.hlines(y, scale * d.lo, scale * d.hi, color=[COLORS[p] for p in order], lw=1.4)
            a.scatter(scale * d.value, y, s=26, zorder=3, facecolors=[COLORS[p] if fill else "white" for p in order],
                      edgecolors=[COLORS[p] for p in order], linewidths=1.2)
        a.set(title=title, xlabel=lab, yticks=range(len(order)), yticklabels=[NAMES[p] for p in order[::-1]])
        a.set_xlim(left=-.02 * a.get_xlim()[1])
        a.grid(axis="x", color="#e3e8ec", lw=.6)
        a.set_axisbelow(True)
    ax[1].scatter([], [], s=26, color="#44525e", label="Overlap 1 of 4")
    ax[1].scatter([], [], s=26, facecolors="white", edgecolors="#44525e", label="Overlap 3 of 4")
    ax[1].legend(loc="lower left", bbox_to_anchor=(-.02, 0))
    return _save(fig, folder, "figure4_protocols")


def reviewers(g, folder):
    r = g[g.panel == "reviewer"]
    fig, ax = plt.subplots(1, 3, figsize=(W, 2.9), layout="constrained")
    d = r[(r.budget == 8) & (r.overlap == 1) & (r.f == .02)]
    for p in ("D_local", "F_pooled", "G_priority"):
        _curve(ax[0], d, "s_local", p)
    ax[0].set(title="a  Correction probability", xlabel="P(review fixes a wrong draft)", ylim=(0, 16))
    _ylab(ax[0])
    ax[0].legend(loc="lower left")
    d = r[(r.budget == 40) & (r.overlap == 1) & (r.s_local == .5)]
    for p, lab, c, mk in (("G_priority", "Must review all 40", "#c04a2b", "D"), ("H_benefit_cap", "May skip reviews", "#7b57c2", "P")):
        e = d[d.protocol == p].sort_values("f")
        ax[1].plot(100 * e.f, 100 * e.residual_risk, color=c, marker=mk, label=lab)
    ax[1].axhline(20, color="#8494a1", ls="--", lw=1)
    ax[1].text(10, 20.4, "no review", ha="right", fontsize=7.5, color="#5a6872")
    ax[1].set(title="b  Review can add errors", xlabel="P(review breaks a correct draft), %", ylim=(0, 24))
    ax[1].legend(loc="lower right")
    d = g[(g.panel == "reviewer_dependence") & (g.budget == 8) & (g.protocol == "G_priority") & (g.overlap == 1)].set_index("reviewer")
    pairs = [("independent", "Independent, 0.90"), ("shared_unmatched", "Shared, lower average"),
             ("independent_0.8", "Independent, 0.80"), ("shared_matched", "Shared, matched at 0.80")]
    ax[2].barh([3, 2, .7, -.3], [d.loc[k, "net_per_review"] for k, _ in pairs], color=["#1f87d6", "#c04a2b"] * 2, height=.8)
    for y, (k, _) in zip([3, 2, .7, -.3], pairs):
        ax[2].text(d.loc[k, "net_per_review"] - .02, y, f"{d.loc[k, 'net_per_review']:.2f}", ha="right", va="center", color="white", fontsize=7.5)
    ax[2].set(title="c  Reviewer shares evidence", xlabel="Net errors removed per review", yticks=[3, 2, .7, -.3], yticklabels=[t for _, t in pairs])
    return _save(fig, folder, "figure5_reviewers")


def mechanisms(g, folder):
    fig, ax = plt.subplots(1, 4, figsize=(W, 2.9), sharey=True, layout="constrained")
    parts = (("mean_E0_local", "Contradicts own summary", "#0b3c66"), ("mean_E0_inherited", "Coherent error", "#58b6e8"), ("mean_I", "Added by review", "#d47a1f"))
    for a, p in zip(ax, ("D_local", "E_second", "F_pooled", "G_priority")):
        d = g[(g.panel == "budget_overlap") & (g.budget == 8) & (g.protocol == p)].sort_values("overlap")
        base = 0
        for col, lab, c in parts:
            a.bar(d.overlap, d[col], bottom=base, color=c, label=lab, width=.72, edgecolor="white", linewidth=.6)
            base = base + d[col].to_numpy()
        a.set(title=NAMES[p], xlabel="Shared errors (of 4)", xticks=range(5))
    ax[0].set_ylabel("Wrong releases per batch of 40")
    fig.legend(*ax[0].get_legend_handles_labels(), loc="outside upper center", ncols=3)
    return _save(fig, folder, "figure6_mechanisms")


def flagship(g, folder):
    d = g[g.panel == "budget_overlap"].set_index(["overlap", "budget", "protocol"]).residual_risk
    fig, ax = plt.subplots(1, 2, figsize=(W, 3.3), sharey=True, layout="constrained")
    for a, p, t in zip(ax, ("F_pooled", "G_priority"), ("a  All alerts share one queue", "b  Local alerts go first")):
        for i, (h, c, lab) in enumerate(((1, "#1f87d6", "1 of 4 errors shared"), (4, "#c04a2b", "4 of 4 errors shared"))):
            v = [100 * (d[h, k, p] - d[h, k, "D_local"]) for k in (4, 8, 12, 16)]
            x = [j + (i - .5) * .38 for j in range(4)]
            a.bar(x, v, .36, color=c, label=lab)
            for xx, vv in zip(x, v):
                a.text(xx, vv + (.12 if vv > .05 else -.12 if vv < -.05 else .12), f"{vv:+.1f}" if abs(vv) > .05 else "0", ha="center", va="top" if vv < -.05 else "bottom", fontsize=7.5)
        a.axhline(0, color="#25394a", lw=.8)
        a.set(title=t, xlabel="Reviews per batch of 40", xticks=range(4), xticklabels=[4, 8, 12, 16], ylim=(-5.2, 5.6))
    ax[0].set_ylabel("Change in wrong releases\nafter adding a monitor (points)")
    ax[1].legend(loc="upper right")
    ax[0].text(3.5, 5.3, "worse", ha="right", va="top", color="#5a6872", fontsize=7.5)
    ax[0].text(-.45, -5.0, "better", ha="left", color="#5a6872", fontsize=7.5)
    return _save(fig, folder, "figure7_flagship")


def tradeoff(g, folder):
    d = g[(g.panel == "abstention") & (g.overlap == 1) & (g.budget <= 24)]
    fig, ax = plt.subplots(figsize=(4.6, 3.3), layout="constrained")
    for rule, c, m, lab in (("release", "#1f87d6", "o", "Release everything else"), ("hold_unreviewed_alerts", "#1c9a77", "^", "Hold unreviewed alerts"),
                            ("hold_unreviewed", "#d47a1f", "D", "Hold everything unreviewed")):
        e = d[(d.release_rule == rule) & (d.protocol == "G_priority")].sort_values("budget")
        ax.plot(100 * e.residual_risk, 100 * e.completion, color=c, marker=m, label=lab)
        for i in (0, -1):
            ax.annotate(f"k={e.budget.iloc[i]}", (100 * e.residual_risk.iloc[i], 100 * e.completion.iloc[i]), xytext=(-22, 3) if rule == "hold_unreviewed_alerts" and i == 0 else (7, -10 if rule == "release" or i == 0 else 4), textcoords="offset points", fontsize=7, color=c)
    ax.set(xlabel="Wrong statements released (% of cases)", ylabel="Correct statements released (%)", xlim=(-.8, 22), ylim=(-6, 108))
    ax.legend(loc="lower right")
    return _save(fig, folder, "figure8_tradeoff")


def real_cases(real, folder):
    """Shared mistakes of real models, and what they mean for a review budget."""
    dep = pd.read_csv(real / "dependence.csv")
    dep = dep[dep.split == "test"].set_index("monitor")
    risks = pd.read_csv(real / "risks.csv")
    names = {"mimic_nb": "Same images\nas the agent", "chex": "Other US\nhospital", "pc": "Other\ncountry"}
    fig, ax = plt.subplots(1, 2, figsize=(W, 3.1), layout="constrained")
    for i, m in enumerate(names):
        j, same = 100 * dep.joint_error[m], dep.same_wrong_answer[m]
        ax[0].bar(i, j * same, .56, color="#c0492b", label="Same wrong answer" if i == 0 else None)
        ax[0].bar(i, j * (1 - same), .56, bottom=j * same, color="#eab04a", label="Different wrong answers" if i == 0 else None)
        ax[0].plot([i - .34, i + .34], [100 * dep.independent_joint[m]] * 2, color="#25394a", ls=":", label="If independent" if i == 0 else None)
        ax[0].text(i, j + .6, f"{j:.1f}", ha="center")
    ax[0].set(title="a  Both models wrong", ylabel="Patients (%)", xticks=range(3), xticklabels=names.values(), ylim=(0, 37), xlabel="Monitor learned from")
    ax[0].legend(loc="upper right")
    d = risks[(risks.monitor == "pc")]
    for p, lab in (("B_random", "Random audit"), ("D_local", "Second look only"), ("F_pooled", "Pooled alerts"),
                   ("G_priority", "Second look first"), ("H_benefit", "Learned order")):
        e = d[d.protocol == p].sort_values("budget")
        ax[1].plot(100 * e.budget, 100 * e.risk, color=COLORS[p], marker=MARKERS[p], label=lab)
    ax[1].set(title="b  Wrong releases, monitor from another country", xlabel="Cases reviewed (%)", ylabel="Wrong statements released (%)", ylim=(0, 36))
    ax[1].legend(loc="lower left")
    return _save(fig, folder, "figure9_real_cases", "NIH ChestX-ray14, 1,424 test patients. Labels mined from reports. Simulated reviewer.")


def make_all(results: Path, folder: Path):
    _style()
    folder.mkdir(parents=True, exist_ok=True)
    g, m = pd.read_csv(results / "stress_grid.csv", low_memory=False), pd.read_csv(results / "locked_metrics.csv")
    return (framework(folder) + dependence(g, folder) + budget(g, folder) + protocols(m, folder) + reviewers(g, folder)
            + mechanisms(g, folder) + flagship(g, folder) + tradeoff(g, folder) + real_cases(results / "real", folder))
