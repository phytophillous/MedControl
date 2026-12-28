"""Run locally with streamlit run app/dashboard.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import pandas as pd
import streamlit as st

from medcontrol import MedControl
from medcontrol.review import Feedback
from medcontrol.review.history import ReviewHistory, queue_order_digest
from medcontrol.robustness import drift, shift
from app.research_reports import render_research_reports, percent
from app.api_review import render_api_review
from app.review_display import show_case

ROOT = Path(__file__).resolve().parents[1]

st.set_page_config(page_title="MedControl | Research", layout="wide")
st.title("MedControl")
st.caption("Research preview · Synthetic or approved public data only · No clinical decisions")
lab, reliability, review = st.tabs(["Research Lab", "Model Reliability", "Review Workspace"])
mc = MedControl()


def read(upload, source="local-upload"):
    if upload is None:
        return mc.load_data(ROOT/"examples/predictions.csv",
                            source="synthetic-v1")
    if upload.size > 1_000_000:
        raise ValueError("File exceeds 1 MB")
    suffix = Path(upload.name).suffix.lower()
    if suffix not in (".csv",".json",".jsonl"):
        raise ValueError("Unsupported file type")
    with TemporaryDirectory() as folder:
        path = Path(folder)/("input"+suffix)
        path.write_bytes(upload.getvalue())
        data = mc.load_data(path, source=source)
    if sum(r.n_classes for r in data.rows)>200000 or len(data.manifest["models"])>12:
        raise ValueError("Dataset exceeds preview limits")
    return data


def render_dataset_settings():
    st.subheader("Compare model outputs")
    upload = st.file_uploader("Load a dataset or explore the synthetic example", type=["csv","json","jsonl"])
    source = st.text_input("Dataset provenance (public alias)",value="local-upload",max_chars=160) if upload else "synthetic-v1"
    bins = st.slider("Calibration bins", 2, 30, 10)
    try:
        data = read(upload,source)
        result = mc.evaluate(data, bins=bins)
    except (ValueError,OSError,RecursionError,OverflowError):
        st.error("Check the record format, model versions and reference consistency.")
        st.stop()
    manifest = result.manifest
    stats = st.columns(2)
    stats[0].metric("Cases",len({r.case_id for r in data.rows}))
    stats[1].metric("Models",len(manifest["models"]))
    stats[0].metric("Endpoints",len(result.endpoints))
    stats[1].metric("Labeled predictions",sum(r.reference_label is not None for r in data.rows))
    label = st.selectbox("Endpoint", list(result.endpoints))
    panel = result.endpoints[label]
    with st.expander("Reproducibility manifest"):
        st.json(manifest)
    st.download_button("Download aggregate report", result.report(), "report.json",mime="application/json")
    return data,result,manifest,label,panel,bins


with lab:
    settings,research = st.columns([1,1.3],gap="large")
    with settings:
        data,result,manifest,label,panel,bins = render_dataset_settings()
    with research:
        render_research_reports(mc,ROOT)
with reliability:
    st.subheader("Performance and calibration")
    models = panel["models"]
    keys = ("total","labeled","error_rate","auroc","auprc","balanced_accuracy",
            "brier_score","ece","mean_entropy","aurc")
    st.dataframe(pd.DataFrame({a:{k:m.get(k) for k in keys} for a,m in models.items()}).T)
    agent = st.selectbox("Draft model", list(models))
    metrics = models[agent]
    if "by_class" in metrics:
        st.dataframe(pd.DataFrame(metrics["by_class"]).T)
    curve = metrics["calibration_curve"]
    if curve:
        st.caption("Observed rate versus predicted probability. Empty bins are omitted.")
        st.scatter_chart(pd.DataFrame(curve), x="predicted", y="observed", size="count")
    if metrics["risk_coverage"]:
        st.subheader("Risk and coverage")
        st.line_chart(pd.DataFrame(metrics["risk_coverage"]),x="coverage",y="selective_risk")
    st.subheader("Paired failures")
    st.metric("Ensemble disagreement",percent(panel["ensemble_disagreement"]))
    st.dataframe(panel["pairs"],hide_index=True)
    with st.expander("Multi-model failure patterns"):
        st.caption("Model order: "+", ".join(panel["pattern_order"]))
        st.dataframe([dict(pattern=k,complete_labeled_cases=v) for k,v in panel["patterns"].items()])
    reference = st.file_uploader("Optional reference window", type=["csv","json","jsonl"],key="reference_input")
    if reference:
        try:
            ref_data = read(reference)
            base = mc.evaluate(ref_data,bins=bins)
            before = [r for r in ref_data.rows if r.label==label and r.agent_id==agent]
            after = [r for r in data.rows if r.label==label and r.agent_id==agent]
            if (base.manifest["task"]!=manifest["task"] or not before or
                    before[0].n_classes!=after[0].n_classes):
                raise ValueError("incomparable window")
            st.subheader("Reference-to-current drift")
            if before[0].model_version!=after[0].model_version:
                st.warning("Model version changed between windows. Differences may reflect both model and data changes.")
            st.dataframe([drift(base.endpoints[label]["models"][agent],metrics)],hide_index=True)
            if all(r.confidence is not None for r in before+after):
                st.dataframe([shift([r.confidence for r in before],[r.confidence for r in after],
                                    [.2,.4,.6,.8])],hide_index=True)
            st.caption("Observed differences do not identify their cause. Confidence shift is shown only when both windows provide confidence scores.")
        except (ValueError,KeyError,OSError,RecursionError,OverflowError):
            st.warning("Use comparable windows with the same task, endpoint and draft model.")


def render_review():
    st.subheader("Prioritized research drafts")
    mode = st.radio("Review mode",["Local session","Team API session"],horizontal=True)
    if mode=="Team API session":
        render_api_review()
        return
    if len(models)<2:
        st.info("Two models are required for paired review.")
        return
    monitor = st.selectbox("Second model", [m for m in models if m != agent])
    policy = st.selectbox("Review policy", ["hybrid","uncertainty","disagreement","random","first"])
    capacity = len({r.case_id for r in data.rows if r.label==label and r.agent_id==agent})
    budget = st.number_input("Review capacity",0,capacity,min(10,capacity))
    context = dict(dataset=manifest["sha256"],source=manifest["source"],label=label,
                   agent=agent,monitor=monitor,policy=policy,budget=budget,seed=0,
                   order=queue_order_digest(data,label,agent,monitor))
    if "review_history" not in st.session_state:
        st.session_state.review_history = ReviewHistory()
    history = st.session_state.review_history
    try:
        session = history.open(context,lambda:mc.review_workspace(data,label,agent,monitor,budget,policy))
    except ValueError:
        st.warning("Unable to create a review queue. Check paired predictions and uncertainty, or export the history.")
        return
    workspace = session.workspace
    st.caption("Queues and feedback are retained in this browser session for one hour. Switching settings preserves existing queues.")
    columns = st.columns(3)
    columns[0].metric("Queued cases",len(workspace.queue))
    columns[1].metric("Reviewed",session.revision)
    columns[2].metric("Remaining",len(workspace.queue)-session.revision)
    item = workspace.next_case()
    if item:
        st.caption("Priority is a heuristic score. Review time includes idle time.")
        show_case(item)
        widget = session.id+str(session.revision)
        action = st.radio("Research decision",["accept","correct","reject"],horizontal=True,key="action"+widget)
        correction = st.number_input("Replacement class",0,workspace.classes[item["key"]]-1,
                                     key="correction"+widget) if action=="correct" else None
        reason = st.text_input("Reason code (no identifiers)",max_chars=100,key="reason"+widget)
        if st.button("Record feedback",key="feedback"+widget):
            try:
                history.record(session,revision=session.revision,
                               decision=Feedback(key=item["key"],action=action,correction=correction,
                                                 reason=reason or None,duration_s=monotonic()-session.started))
                st.rerun()
            except ValueError:
                st.error("Corrections require a different class and a reason, or the review item expired.")
    else:
        st.success("Queue complete")
    st.subheader("Session history")
    st.dataframe(json.loads(workspace.export()),hide_index=True)
    st.download_button("Export feedback",workspace.export(),"feedback.json",mime="application/json")
    with st.expander("Other review queues"):
        st.dataframe(history.summaries(),hide_index=True)
        st.download_button("Export all retained feedback",history.export(),"review_history.json",mime="application/json")


with review:
    render_review()
