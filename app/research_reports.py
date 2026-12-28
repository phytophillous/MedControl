"""Views of approved aggregate research artifacts in the local dashboard."""
import json

import pandas as pd
import streamlit as st

from medcontrol.evaluation import Submission
from medcontrol.evaluation.detection import DetectionPanel
from medcontrol.evaluation.findings import FindingPanel
from medcontrol.federated import RoundContract, _unique_json_fields

LIMIT = 1_000_000
REPORTS = (
    "Federated evaluation", "Encrypted-sum experiment", "Differential privacy utility",
    "Cryptographic benchmarks", "Locked oversight and shift study", "Public MRI QA agreement",
    "Policy benchmark submission", "Detection outputs", "Structured findings",
)


def _read(root, name):
    return json.loads((root/"benchmarks"/name).read_text(encoding="utf-8-sig"))


def _upload(upload):
    if upload.size>LIMIT:
        raise ValueError("File exceeds 1 MB")
    return json.loads(upload.getvalue().decode("utf-8-sig"),object_pairs_hook=_unique_json_fields)


def _download(report, name):
    st.download_button("Download selected report",json.dumps(report,indent=2,allow_nan=False),
                       name,mime="application/json")


def percent(value):
    return f"{value:.1%}" if value is not None else "—"


def _federated(mc, root):
    upload = st.file_uploader("Approved site-summary bundle (JSON)",type=["json"],key="federated_input")
    bundle = _upload(upload) if upload else _read(root,"m1_demo_bundle.json")
    if not isinstance(bundle,dict) or set(bundle)!={"contract","payloads"}:
        raise ValueError("Expected contract and serialized site payloads")
    contract = RoundContract.model_validate(bundle["contract"])
    if (not isinstance(bundle["payloads"],list) or len(bundle["payloads"])>100
            or len(contract.expected_sites)>100):
        raise ValueError("Too many site summaries")
    result = mc.aggregate_sites(contract,bundle["payloads"])
    c,m = result.counts,result.metrics
    columns = st.columns(4)
    columns[0].metric("Participating sites",len(result.sites))
    columns[1].metric("Labeled pairs",c.labeled)
    columns[2].metric("Joint error",percent(m.joint_error))
    columns[3].metric("Error overlap",percent(m.error_overlap))
    st.dataframe([dict(site=r.site.site_id,cases=r.counts.union_cases,labeled=r.counts.labeled,
                       excluded=r.counts.excluded,joint_error=r.metrics.joint_error,
                       overlap=r.metrics.error_overlap,phi=r.metrics.error_correlation)
                  for r in result.sites],hide_index=True)
    st.caption("Plaintext summary pooling assumes patient-disjoint cohorts. Counts can disclose rare events.")
    _download(result.model_dump(mode="json"),"federated_report.json")


def _secure(root):
    result = _read(root,"m2_secure_demo.json")
    columns = st.columns(3)
    columns[0].metric("Participating sites",result["participants"])
    columns[1].metric("Encrypted site messages",f'{result["site_ciphertext_bytes"]:,} B')
    columns[2].metric("Combined ciphertext",f'{result["aggregate_ciphertext_bytes"]:,} B')
    st.dataframe([result["metrics"]],hide_index=True)
    st.caption("Saved synthetic BFV experiment. Separate trusted trustee and complete-roster assumption apply.")
    _download(result,"secure_demo.json")


def _privacy(root):
    data = _read(root,"m3_dp_utility.json")
    df = pd.DataFrame(data)
    df["patients"] = df["patients"].astype(str)
    st.line_chart(df,x="epsilon",y="median_relative_l1",color="patients")
    st.dataframe(df[["patients","epsilon","median_relative_l1","p95_relative_l1",
                    "median_joint_error_distortion"]],hide_index=True)
    st.caption("Seeded public synthetic utility study. Private releases and ledger administration stay with the trusted curator.")
    _download(data,"dp_utility.json")


def _crypto(root):
    data = _read(root,"pqc_m4.json")
    rows = [dict(algorithm=r["algorithm"],median_us=r["elapsed_ns"]["median"]/1000,
                 p95_us=r["elapsed_ns"]["p95"]/1000,public_key_bytes=r["public_bytes"]["min"],
                 payload_bytes=r["payload_bytes"]["min"]) for r in data["results"]]
    st.dataframe(rows,hide_index=True)
    st.bar_chart(pd.DataFrame(rows),x="algorithm",y="median_us")
    st.caption(f'Saved local benchmark, cryptography {data["cryptography"]}. Wall time includes key generation and round trip.')
    _download(data,"crypto_benchmark.json")


def _oversight(root):
    data = _read(root,"m5_synthetic_report.json")
    df = pd.DataFrame(data["summary"])
    columns = st.columns(3)
    scenario = columns[0].selectbox("Scenario",list(df["scenario"].unique()))
    profile = columns[1].selectbox("Reviewer profile",list(df["profile"].unique()))
    selected = df[(df["scenario"]==scenario)&(df["profile"]==profile)]
    budgets = sorted(selected["budget"].unique())
    budget = columns[2].selectbox("Study budget",budgets,index=budgets.index(16) if 16 in budgets else 0)
    rows = selected[selected["budget"]==budget]
    policies = list(rows["policy"])
    default = [p for p in ("legacy_random","legacy_correlation","four_cell_milp","full_greedy","full_milp")
               if p in policies]
    chosen = st.multiselect("Policy comparison chart",policies,default=default)
    if chosen:
        st.bar_chart(rows[rows["policy"].isin(chosen)],x="policy",y="residual_risk")
    st.dataframe(rows[["policy","residual_risk","cost","coverage","versus_random",
                       "versus_random_ci95","versus_matched_greedy_ci95"]],hide_index=True)
    st.subheader("Shift detection")
    st.dataframe([r for r in data["detection"] if r["scenario"]==scenario],hide_index=True)
    st.caption("Exploratory synthetic outcomes. Intervals use paired whole batches and hypothetical reviewer profiles.")
    _download(data,"m5_summary.json")


def _mri(root):
    data = _read(root,"m6_mri_edit_agreement.json")
    st.metric("Evaluated reviewed MRI pairs",data["evaluated_pairs"])
    rows = []
    for label,result in data["by_segment"].items():
        metrics = result["metrics"]
        rows.append(dict(segment=label,evaluated=result["evaluated"],missing=result["missing_segment"],
                         dice=metrics["dice"]["mean"],dice_ci95=metrics["dice"]["mean_ci95"],
                         iou=metrics["iou"]["mean"],hausdorff_mm=metrics["hausdorff"]["mean"]))
    st.dataframe(rows,hide_index=True)
    st.caption("Agreement with AI-conditioned reviewed QA masks, with no independent blinded reference. Source: BAMF-AIMI v2.0.2 (CC BY 4.0).")
    st.markdown("[Dataset provenance](https://zenodo.org/records/13244892)")
    _download(data,"mri_edit_agreement.json")


def _benchmark(mc,root):
    upload = st.file_uploader("Synthetic benchmark submission JSON",type=["json"],key="benchmark_input")
    submission = Submission.model_validate(_upload(upload) if upload else _read(root,"demo.json"))
    if len(submission.batches)>20 or len(submission.budgets)>10 or (
            len(submission.development)+sum(len(b) for b in submission.batches)>10000) or any(
                b>2**31-1 for b in submission.budgets):
        raise ValueError("Submission exceeds preview limits")
    result = mc.evaluate_benchmark(submission)
    st.dataframe(result["summary"],hide_index=True)
    _download(result,"policy_benchmark.json")


def _external(mc,kind):
    upload = st.file_uploader("Approved structured output panel JSON",type=["json"],key=kind)
    if upload is None:
        st.info("Upload a validated DetectionPanel or FindingPanel. See the M6 API guide for the data format.")
        return
    data = _upload(upload)
    if kind=="Detection outputs":
        panel = DetectionPanel.model_validate(data)
        boxes = sum(len(c.reference)+len(c.predictions) for c in panel.cases)
        if (boxes>10000 or len(panel.classes)*(len(panel.cases)+boxes)>100000
                or sum(len(c.reference)*len(c.predictions) for c in panel.cases)>1_000_000):
            raise ValueError("Detection workload exceeds preview limits")
        result = mc.evaluate_detection(panel)
        st.dataframe([dict(label=k,**{n:v for n,v in r.items() if n!="curve"})
                      for k,r in result["by_class"].items()],hide_index=True)
    else:
        panel = FindingPanel.model_validate(data)
        if len(panel.rows)>10000:
            raise ValueError("Too many finding records")
        result = mc.evaluate_findings(panel)
        st.dataframe([dict(model=model,finding=finding,**values)
                      for model,r in result["models"].items() for finding,values in r["findings"].items()],
                     hide_index=True)
    _download(result,"external_evaluation.json")


def render_research_reports(mc,root):
    st.subheader("Research reports and experiments")
    selected = st.selectbox("Research report",REPORTS)
    renderers = dict(zip(REPORTS[1:6],(_secure,_privacy,_crypto,_oversight,_mri)))
    try:
        if selected=="Federated evaluation":
            _federated(mc,root)
        elif selected=="Policy benchmark submission":
            _benchmark(mc,root)
        elif selected in renderers:
            renderers[selected](root)
        else:
            _external(mc,selected)
    except (ValueError,KeyError,TypeError,OSError,RecursionError,OverflowError):
        st.error("Unable to evaluate this approved report. Check the format, limits and provenance.")
