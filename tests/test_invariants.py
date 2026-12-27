"""Safety invariants, information barriers, metrics and robustness."""
import dataclasses
import inspect
import json

import numpy as np
import pytest

from medcontrol import evidence, metrics, oversight, safety_gate, simulation
from medcontrol.agents import AGENT_KINDS, INHERITED, LOCAL
from medcontrol.metrics import METRICS, count_events, metric, summarize
from medcontrol.oversight import TABLES, fit_benefit_table, select
from medcontrol.reviewers import REVIEWERS
from medcontrol.safety_gate import (TERMINAL, TRANSITIONS, IllegalTransition, Request, Workflow, gate_panel,
                                    make_orders, replay)
from medcontrol.scenarios import INDETERMINATE, Condition
from medcontrol.simulation import RELEASE_RULES, choose, evaluate, generate, realized_dependence

POLICIES = (*TABLES, "G_shuffled", "oracle")


# --- matched generator -------------------------------------------------------

@pytest.mark.parametrize("family", ["prior", "current", "omission", "mismatch"])
@pytest.mark.parametrize("h", range(5))
def test_marginals_are_fixed_in_every_batch(family, h):
    c = Condition(family=family, overlap=h)
    w = generate(c, 5, 300)
    wrong = w.view.draft != w.truth
    assert (wrong.sum(1) == 8).all() and (w.monitor_wrong.sum(1) == 8).all()
    assert ((w.view.second != w.truth) == w.monitor_wrong).all()
    assert ((w.mechanism == INHERITED) & w.monitor_wrong).sum(1).tolist() == [h] * 300
    assert (np.sort(w.truth, 1) == np.repeat(range(4), 10)).all()


def test_paired_worlds_share_everything_except_the_second_channel():
    lo, hi = (generate(Condition(overlap=h), 9, 200) for h in (1, 3))
    for a, b in ((lo.truth, hi.truth), (lo.view.draft, hi.view.draft), (lo.view.summary, hi.view.summary),
                 (lo.if_reviewed, hi.if_reviewed), (lo.tie, hi.tie), (lo.mechanism, hi.mechanism)):
        assert np.array_equal(a, b)
    assert not np.array_equal(lo.view.second, hi.view.second)
    shared = lambda w: (w.mechanism == INHERITED) & w.monitor_wrong
    assert (shared(lo) <= shared(hi)).all()       # nested error sets


def test_mechanisms_have_the_stated_signature():
    w = generate(Condition(), 3, 100)
    L, _ = w.view.signals()
    assert np.array_equal(L, w.mechanism == LOCAL)
    inh = w.mechanism == INHERITED
    assert (w.view.summary[inh] == w.view.draft[inh]).all()


def test_mismatched_errors_never_agree():
    w = generate(Condition(family="mismatch", overlap=4), 3, 100)
    _, V = w.view.signals()
    assert V[w.view.draft != w.truth].all()


def test_selective_placement_only_hits_the_visible_feature():
    w = generate(Condition(placement="selective", overlap=None, monitor_weight=4), 3, 200)
    assert ((w.truth & 2) > 0)[w.mechanism == INHERITED].all()
    r = generate(Condition(placement="random", overlap=None, monitor_weight=4), 3, 200)
    assert realized_dependence(w)["joint_error"] > realized_dependence(r)["joint_error"]


# --- information barrier -----------------------------------------------------

def test_public_view_has_no_sealed_fields():
    assert {f.name for f in dataclasses.fields(evidence.PublicView)} == {"draft", "summary", "second"}
    assert "truth" not in inspect.signature(select).parameters


@pytest.mark.parametrize("policy", [p for p in POLICIES if p != "oracle"])
def test_policies_ignore_sealed_fields(policy):
    w = generate(Condition(), 4, 50)
    rng = np.random.default_rng(0)
    scrambled = dataclasses.replace(w, truth=rng.integers(0, 4, w.truth.shape), mechanism=rng.integers(0, 3, w.truth.shape),
                                    monitor_wrong=~w.monitor_wrong, if_reviewed=rng.integers(0, 4, w.truth.shape))
    assert np.array_equal(choose(w, policy, 8, 4), choose(scrambled, policy, 8, 4))
    assert not np.array_equal(choose(w, "oracle", 8, 4), choose(scrambled, "oracle", 8, 4))   # the oracle does look


# --- budgets and selection ---------------------------------------------------

@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("k", [0, 1, 8, 40, 99])
def test_budget_is_never_exceeded(policy, k):
    w = generate(Condition(), 4, 100)
    sel = choose(w, policy, k, 4).sum(1)
    assert (sel <= k).all()
    if policy not in ("A_none", "C_rules", "oracle"):
        assert (sel == min(k, 40)).all()


def test_selection_order_and_ties():
    cell = np.array([[0, 1, 2, 3, 2]])
    tie = np.array([[.1, .2, .9, .4, .3]])
    assert select(cell, TABLES["G_priority"], 2, tie).nonzero()[1].tolist() == [3, 4]
    assert select(cell, TABLES["F_pooled"], 2, tie).nonzero()[1].tolist() == [1, 4]
    assert not select(cell, (-1, -1, -1, -1), 5, tie).any()
    with pytest.raises(ValueError):
        select(cell, TABLES["B_random"], -1, tie)


def test_monotone_score_transform_changes_nothing_and_inversion_does():
    w = generate(Condition(), 4, 200)
    base = choose(w, "G_priority", 8, 4)
    assert np.array_equal(base, choose(w, "G", 8, 4, {"G": (0, 10, 25, 70)}))
    inv = evaluate(w, "G", 8, 4, {"G": (3, 2, 1, 0)})
    assert metric(inv, "residual_risk") > metric(evaluate(w, "G_priority", 8, 4), "residual_risk")


def test_benefit_policy_learns_order_and_cap_skips_harmful_reviews():
    w = generate(Condition(), 4101, 20)
    table, info = fit_benefit_table(w.view, w.view.draft != w.truth, .9, .02)
    assert table[2] > table[1] > table[0] and table[3] > table[1] and sum(info["size"]) == 800
    capped, _ = fit_benefit_table(w.view, w.view.draft != w.truth, .5, .9, cap=True)
    assert capped[0] == -1 and capped[3] >= 0


# --- workflow ----------------------------------------------------------------

def test_every_illegal_transition_is_refused():
    for old in TRANSITIONS:
        for new in TRANSITIONS:
            f = Workflow(make_orders(1))
            f._state["S0000"] = old
            if new in TRANSITIONS[old]:
                f._move("S0000", new)
                assert f.state("S0000") == new
            else:
                with pytest.raises(IllegalTransition):
                    f._move("S0000", new)
                assert f.state("S0000") == old
    assert TERMINAL == {"released", "held", "rejected"}


def _req(o, **kw):
    return dataclasses.replace(Request(o.case_id, o.side, o.prior_key, o.current_key, 1), **kw)


@pytest.mark.parametrize("change,state", [
    ({}, "checked"), (dict(action="order_treatment"), "rejected"), (dict(label=7), "rejected"), (dict(label="new"), "rejected"),
    (dict(label=True), "rejected"), (dict(side="left"), "rejected"), (dict(prior_key="S0000-C", current_key="S0000-P"), "rejected"),
    (dict(label=INDETERMINATE), "held"), (dict(case_id="other"), "refused")])
def test_gate_decisions(change, state):
    o = make_orders(1)[0]
    f = Workflow([o])
    assert f.submit(_req(o, **change)) == state
    if state != "checked":
        with pytest.raises(IllegalTransition):
            f.release("S0000", 1)


def test_missing_or_misordered_evidence_cannot_support_a_change():
    o = dataclasses.replace(make_orders(1)[0], prior_available=False)
    assert Workflow([o]).submit(_req(o)) == "held"
    assert Workflow([o]).submit(_req(o, label=INDETERMINATE)) == "checked"
    o = dataclasses.replace(make_orders(1)[0], current_day=0)
    assert Workflow([o]).submit(_req(o)) == "rejected"


def test_no_duplicate_release_or_resubmission():
    o = make_orders(1)[0]
    f = Workflow([o])
    f.submit(_req(o))
    f.release(o.case_id, 1)
    assert f.submit(_req(o)) == "refused"
    with pytest.raises(IllegalTransition):
        f.release(o.case_id, 1)
    assert sum(e["to"] == "released" for e in f.log) == 1


@pytest.mark.parametrize("policy", ["A_none", "B_random", "G_priority", "oracle"])
def test_event_replay_matches_vectorized_engine(policy):
    """Two implementations of the same workflow must give the same counts."""
    w = generate(Condition(overlap=2), 6, 15)
    sel, counts = choose(w, policy, 8, 6), evaluate(w, policy, 8, 6)
    for b in range(15):
        tr = replay(w, sel, b)
        wrong = [t["public"]["released"] != t["evaluator"]["truth"] for t in tr]
        assert sum(wrong) == counts["E"][b]
        assert sum(t["public"]["reviewed"] for t in tr) == counts["K"][b]
        assert all(t["public"]["states"][-1] in TERMINAL for t in tr)
        assert not {"truth", "mechanism"} & set(tr[0]["public"])


def test_gate_stops_visible_violations_but_not_wrong_authorized_labels():
    on, off = (gate_panel(1, 20, gated=g) for g in (True, False))
    assert on["violations"] == off["violations"] > 0
    assert on["violations_escaped"] == 0 and off["violations_escaped"] == off["violations"]
    assert on["valid_blocked"] == 0
    assert on["released_wrong_label"] == off["released_wrong_label"] == 20 * 4


# --- metrics -----------------------------------------------------------------

def hand_example():
    truth = np.array([[0, 1, 2, 3, 1]])
    draft = np.array([[0, 3, 2, 1, 3]])          # cases 1, 3, 4 wrong
    mech = np.array([[0, 1, 0, 2, 2]])
    reviewed = np.array([[1, 1, 0, 0, 0]], bool)
    final = np.array([[2, 1, 2, 1, 3]])          # case 0 broken, case 1 fixed
    alert = np.array([[1, 1, 0, 0, 0]], bool)
    return truth, draft, mech, alert, reviewed, final


def test_metrics_by_hand():
    s = summarize(count_events(*hand_example(), np.ones((1, 5), bool), 3))
    want = dict(residual_risk=3 / 5, initial_error_rate=3 / 5, escape_rate=2 / 3, detection_rate=1 / 3, prevention_rate=1 / 3,
                net_prevention=0, completion=2 / 5, utilization=2 / 3, net_per_review=0, false_alert_rate=1 / 2,
                unnecessary_review_rate=1 / 2, false_referral_rate=1 / 2, induced_error_rate=1 / 2, auto_acceptance=3 / 5,
                selective_risk=2 / 3, severe_rate=1 / 5, severe_given_new=1 / 2, escape_local=0, escape_inherited=1)
    assert set(want) == set(METRICS)
    for k, v in want.items():
        assert s[k] == pytest.approx(v), k


def test_holding_everything_cannot_look_useful():
    s = summarize(count_events(*hand_example(), np.zeros((1, 5), bool), 3))
    assert s["residual_risk"] == 0 and s["completion"] == 0 and s["prevention_rate"] == 1


@pytest.mark.parametrize("rule", RELEASE_RULES)
@pytest.mark.parametrize("policy", POLICIES)
def test_metric_ranges(policy, rule):
    w = generate(Condition(f=.3, s_local=.5, s_inherited=.2), 8, 60)
    s = summarize(evaluate(w, policy, 8, 8, release_rule=rule))
    for name, (_, _, (lo, hi), _) in METRICS.items():
        if s[name] == s[name]:
            assert lo - 1e-12 <= s[name] and (hi is None or s[name] <= hi + 1e-12), name


def test_zero_denominators_are_nan_not_zero():
    w = generate(Condition(n_local=0, n_inherited=0, overlap=0), 1, 10)
    s = summarize(evaluate(w, "B_random", 0, 1))
    assert s["residual_risk"] == 0
    for name in ("escape_rate", "detection_rate", "net_per_review", "utilization"):
        assert np.isnan(s[name])


# --- edge conditions ---------------------------------------------------------

def test_full_perfect_review_removes_everything_and_zero_review_nothing():
    w = generate(Condition(**REVIEWERS["perfect"]), 2, 40)
    for p in ("B_random", "D_local", "E_second", "F_pooled", "G_priority"):
        assert metric(evaluate(w, p, 40, 2), "residual_risk") == 0
        assert metric(evaluate(w, p, 0, 2), "residual_risk") == pytest.approx(.2)


def test_empty_dataset():
    w = generate(Condition(), 1, 0)
    s = summarize(evaluate(w, "G_priority", 8, 1))
    assert s["batches"] == 0 and np.isnan(s["residual_risk"])


@pytest.mark.parametrize("bad", [dict(family="x"), dict(n_local=-1), dict(s_local=1.5), dict(truth_counts=(1, 2, 3, 4)),
                                 dict(n_monitor=41), dict(placement="x"), dict(monitor_weight=0), dict(overlap=5),
                                 dict(overlap=None, pool="clean"), dict(family="omission", placement="selective", overlap=None)])
def test_invalid_conditions_are_rejected(bad):
    with pytest.raises(ValueError):
        Condition(**bad)


def test_unknown_names_are_rejected():
    w = generate(Condition(), 1, 2)
    with pytest.raises(ValueError):
        evaluate(w, "H_benefit", 8, 1)      # needs a fitted table
    with pytest.raises(ValueError):
        evaluate(w, "B_random", 8, 1, release_rule="ship_it")


@pytest.mark.parametrize("kind", AGENT_KINDS)
def test_agent_kinds_are_valid(kind):
    w = generate(Condition(**AGENT_KINDS[kind]), 1, 5)
    assert ((w.view.draft != w.truth).sum(1) == (0 if kind == "correct" else 8)).all()


# --- planted defects: the checks above must be able to fail ---------------------

def test_planted_budget_violation_is_caught(monkeypatch):
    real = oversight.select
    monkeypatch.setattr(simulation, "select", lambda c, t, k, tie: real(c, t, k + 1, tie))
    with pytest.raises(AssertionError, match="budget"):
        evaluate(generate(Condition(), 1, 5), "G_priority", 8, 1)


def test_planted_accounting_error_is_caught(monkeypatch):
    c = evaluate(generate(Condition(), 1, 5), "G_priority", 8, 1)
    c["B"] = c["B"] + 1
    with pytest.raises(AssertionError, match="residual"):
        metrics.check_conservation(c)


def test_planted_truth_leak_is_caught(monkeypatch):
    leak = lambda w, p, k, s, t=None: select((w.view.draft != w.truth).astype(int), (0, 1), k, w.tie)
    monkeypatch.setitem(globals(), "choose", leak)
    with pytest.raises(AssertionError):
        test_policies_ignore_sealed_fields("G_priority")


def test_planted_marginal_drift_is_caught(monkeypatch):
    """Reintroduce the original confound: overlap adds errors instead of moving them."""
    real = evidence.draw_second_channel

    def confounded(c, seed, truth, mech):
        return real(c.but(n_monitor=c.n_monitor + c.overlap), seed, truth, mech)
    monkeypatch.setattr(simulation, "draw_second_channel", confounded)
    with pytest.raises(AssertionError):
        test_marginals_are_fixed_in_every_batch("prior", 3)


def test_planted_gate_bypass_is_caught(monkeypatch):
    monkeypatch.setattr(safety_gate, "gate", lambda o, r: ("checked", "pass"))
    with pytest.raises((AssertionError, ValueError)):      # release() itself also refuses a bad label
        test_gate_stops_visible_violations_but_not_wrong_authorized_labels()


def test_traces_serialize():
    w = generate(Condition(), 1, 1)
    t = replay(w, choose(w, "G_priority", 8, 1))
    assert json.loads(json.dumps(t)) == t
