import json

import pytest

from medcontrol import MedControl
from medcontrol.federated import RoundContract
from medcontrol.review import Feedback
from medcontrol.review.history import ReviewHistory, queue_order_digest


def test_sdk_research_connections():
    mc = MedControl()
    with open("benchmarks/m1_demo_bundle.json",encoding="utf-8") as file:
        bundle = json.load(file)
    report = mc.aggregate_sites(RoundContract.model_validate(bundle["contract"]),bundle["payloads"])
    assert report.counts.union_cases == 9
    with open("benchmarks/demo.json",encoding="utf-8") as file:
        assert mc.evaluate_benchmark(json.load(file))["summary"]
    data = mc.load_data("examples/predictions.csv")
    workspace = mc.review_workspace(data,"target","a","b",1)
    assert "reference_label" not in workspace.next_case()


def test_local_history_retention_and_stale_feedback():
    mc = MedControl()
    data = mc.load_data("examples/predictions.csv")
    clock = [0.]
    store = ReviewHistory(retention=10,capacity=2,clock=lambda:clock[0])
    context = dict(dataset="demo",label="target",agent="a",monitor="b",policy="hybrid",budget=1)
    first = store.open(context,lambda:mc.review_workspace(data,"target","a","b",1))
    decision = Feedback(key=first.workspace.next_case()["key"],action="accept",duration_s=1)
    store.record(first,revision=0,decision=decision)
    with pytest.raises(ValueError,match="changed"):
        store.record(first,revision=0,decision=decision)
    second = store.open(context | {"budget":2},lambda:mc.review_workspace(data,"target","a","b",2))
    assert first is not second
    assert store.open(context,lambda:None).revision == 1
    assert len(json.loads(store.export())) == 2
    clock[0] = 11
    assert store.summaries() == []
    with pytest.raises(ValueError,match="expired"):
        store.record(first,revision=1,decision=decision)


def test_reordered_drafts_have_distinct_review_history():
    mc = MedControl()
    data = mc.load_data("examples/predictions.csv")
    reordered = data.model_copy(update={"rows": tuple(reversed(data.rows))})
    assert data.manifest["sha256"] == reordered.manifest["sha256"]
    store = ReviewHistory()
    context = dict(dataset=data.manifest["sha256"], label="target", agent="a",
                   monitor="b", policy="first", budget=1)
    def open_queue(experiment):
        order = queue_order_digest(experiment,"target","a","b")
        return store.open(context | {"order":order},
                          lambda:mc.review_workspace(experiment,"target","a","b",1,"first"))
    first = open_queue(data)
    key = first.workspace.next_case()["key"]
    store.record(first,revision=0,decision=Feedback(key=key,action="accept",duration_s=1))
    second = open_queue(reordered)
    assert second.revision == 0
    assert second.workspace.next_case()["key"] != key
    assert open_queue(data) is first


def test_dashboard_all_reports_and_retained_feedback():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from app.research_reports import REPORTS
    app = AppTest.from_file("../app/dashboard.py",default_timeout=30).run()
    assert not app.exception
    assert len(app.tabs)==3
    for name in REPORTS:
        report = next(w for w in app.selectbox if w.label=="Research report")
        report.select(name).run()
        assert not app.exception
        assert not app.error
    report = next(w for w in app.selectbox if w.label=="Research report")
    report.select("Federated evaluation").run()
    feedback = next(w for w in app.button if w.label=="Record feedback")
    feedback.click().run()
    assert not app.exception
    capacity = next(w for w in app.number_input if w.label=="Review capacity")
    initial = capacity.value
    capacity.set_value(1 if initial!=1 else 2).run()
    capacity = next(w for w in app.number_input if w.label=="Review capacity")
    capacity.set_value(initial).run()
    assert not app.exception
    assert any(s["budget"]==initial and s["reviewed"]==1
               for s in app.session_state["review_history"].summaries())
    mode = next(w for w in app.radio if w.label=="Review mode")
    mode.set_value("Team API session").run()
    assert not app.exception
    assert any(w.label=="Team bearer credential" for w in app.text_input)
    credential = next(w for w in app.text_input if w.label=="Team bearer credential")
    credential.set_value("synthetic-local-token").run()
    port = next(w for w in app.number_input if w.label=="Local API port")
    port.set_value(8001).run()
    assert next(w for w in app.text_input if w.label=="Team bearer credential").value == ""
