"""Run locally with streamlit run app/dashboard.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import pandas as pd
import streamlit as st

from medcontrol import MedControl
from medcontrol.review import Feedback
from medcontrol.review.workspace import Workspace
from medcontrol.robustness import drift

st.set_page_config(page_title="MedControl | Research", layout="wide")
st.title("MedControl")
st.caption("Research preview · Synthetic or approved public data only · No clinical decisions")
lab, reliability, review = st.tabs(["Research Lab", "Model Reliability", "Review Workspace"])
mc = MedControl()


def read(upload):
    if upload is None:
        return mc.load_data(Path(__file__).resolve().parents[1]/"examples/predictions.csv",
                            source="synthetic-v1")
    if upload.size > 1_000_000:
        raise ValueError("File exceeds 1 MB")
    with TemporaryDirectory() as folder:
        path = Path(folder)/("input"+Path(upload.name).suffix.lower())
        path.write_bytes(upload.getvalue())
        return mc.load_data(path, source="local-upload")


with lab:
    st.subheader("Compare model outputs")
    upload = st.file_uploader("Load a dataset or explore the synthetic example", type=["csv","json","jsonl"])
    bins = st.slider("Calibration bins", 2, 30, 10)
    try:
        data = read(upload)
        result = mc.evaluate(data, bins=bins)
    except ValueError:
        st.error("Check the record format, model versions and reference consistency.")
        st.stop()
    label = st.selectbox("Endpoint", list(result.endpoints))
    panel = result.endpoints[label]
    st.json(result.manifest, expanded=False)
    st.download_button("Download aggregate report", result.report(), "report.json")
with reliability:
    st.subheader("Performance and calibration")
    models = panel["models"]
    st.dataframe(pd.DataFrame({a:{k:m[k] for k in ("total","labeled","error_rate","brier_score",
                 "ece","mean_entropy","aurc")} for a,m in models.items()}).T)
    agent = st.selectbox("Draft model", list(models))
    curve = models[agent]["calibration_curve"]
    if curve:
        st.caption("Observed rate versus predicted probability. Empty bins are omitted.")
        st.scatter_chart(pd.DataFrame(curve), x="predicted", y="observed", size="count")
    st.subheader("Paired failures")
    st.dataframe(panel["pairs"])
    reference = st.file_uploader("Optional reference window", type=["csv","json","jsonl"])
    if reference:
        try:
            base = mc.evaluate(read(reference), bins=bins)
            if base.manifest["task"] != result.manifest["task"]:
                raise ValueError
            st.json(drift(base.endpoints[label]["models"][agent], models[agent]))
        except (ValueError, KeyError):
            st.warning("Use comparable windows with the same task, endpoint and draft model.")
with review:
    st.subheader("Prioritized research drafts")
    if len(models)<2:
        st.info("Two models are required for paired review.")
        st.stop()
    monitor = st.selectbox("Second model", [m for m in models if m != agent])
    policy = st.selectbox("Review policy", ["hybrid","uncertainty","disagreement","random","first"])
    budget = st.number_input("Review capacity", 0, len(data.rows), min(10,len(data.rows)))
    key = (data.manifest["sha256"], label, agent, monitor, policy, budget)
    state = st.session_state
    st.caption("Changing data or queue settings starts a new session. Export feedback first.")
    if state.get("queue_key") != key:
        try:
            state.workspace = Workspace(data, label, agent, monitor, budget, policy)
        except ValueError as exc:
            st.warning(str(exc))
            st.stop()
        state.queue_key = key
        state.start = monotonic()
    session = state.workspace
    item = session.next_case()
    if item:
        st.caption("Priority is a heuristic score. Review time includes idle time.")
        st.json(item)
        action = st.radio("Research decision", ["accept","correct","reject"], horizontal=True)
        correction = st.number_input("Replacement class", 0, session.classes[item["key"]]-1) if action=="correct" else None
        reason = st.text_input("Reason code (no identifiers)", max_chars=100, key="reason"+str(len(json.loads(session.export()))))
        if st.button("Record feedback"):
            try:
                session.record(Feedback(key=item["key"], action=action, correction=correction,
                                        reason=reason or None, duration_s=monotonic()-state.start))
                state.start = monotonic()
                st.rerun()
            except ValueError:
                st.error("Corrections require a different class and a reason.")
    else:
        st.success("Queue complete")
    st.subheader("Session history")
    st.dataframe(json.loads(session.export()))
    st.download_button("Export feedback", session.export(), "feedback.json")
