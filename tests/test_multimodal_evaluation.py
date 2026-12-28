import pytest

from medcontrol.evaluation.detection import Box, Detection, DetectionCase, DetectionPanel, evaluate_detection
from medcontrol.evaluation.findings import FindingPanel, FindingPrediction, evaluate_findings


def test_vascular_3d_detection_case_and_class_matching():
    aneurysm = Box(class_id="lesion",bounds=(0,0,0,5,5,5))
    right = Detection(**aneurysm.model_dump(),score=.9)
    duplicate = Detection(**aneurysm.model_dump(),score=.8)
    other = Detection(class_id="other",bounds=(0,0,0,5,5,5),score=.9)
    panel = DetectionPanel(source="synthetic",task="vascular",model_version="v1",
                           frame="millimeter",dimensions=3,classes=("lesion","other"),
                           cases=(DetectionCase(case_id="a",reference=(aneurysm,),predictions=(right,duplicate,other)),
                                  DetectionCase(case_id="b",reference=(),predictions=(right,))))
    result = evaluate_detection(panel,score_threshold=.9)["by_class"]
    assert result["lesion"]["tp"] == 1
    assert result["lesion"]["fp"] == 1
    assert result["lesion"]["average_precision"] == .5  # two tied scores admitted together
    assert result["lesion"]["false_positives_per_case"] == .5
    assert result["other"]["average_precision"] is None
    assert result["other"]["recall"] is None


def test_detection_empty_and_mismatched_geometry():
    panel = DetectionPanel(source="synthetic",task="mri",model_version="v1",
                           frame="voxel",dimensions=2,classes=("lesion",),
                           cases=(DetectionCase(case_id="a",reference=(Box(class_id="lesion",
                                  bounds=(0,0,1,1)),),predictions=()),))
    result = evaluate_detection(panel)["by_class"]["lesion"]
    assert result["average_precision"] == result["recall"] == 0
    assert result["precision"] is None
    with pytest.raises(ValueError):
        DetectionPanel.model_validate(panel.model_dump() | {"dimensions":3})
    with pytest.raises(ValueError):
        Box(class_id="lesion",bounds=(1,0,0,1))


def test_structured_finding_coverage_and_abstention():
    rows = tuple(FindingPrediction(case_id=f"case-{i}",model_id="vlm",model_version="1",
                                   finding="synthetic finding",decision=decision,reference=reference)
                 for i,(decision,reference) in enumerate((
                     ("present","present"),("absent","present"),("uncertain","present"),
                     ("abstain","absent"),("missing",None),("present","indeterminate"))))
    panel = FindingPanel(source="synthetic",ontology_version="1",findings=("synthetic finding",),rows=rows)
    r = evaluate_findings(panel)["models"]["vlm"]["findings"]["synthetic finding"]
    assert r["coverage"] == .5
    assert r["labeled_coverage"] == .5
    assert r["selective_risk"] == .5
    assert r["sensitivity_decided"] == .5
    assert r["specificity_decided"] is None
    assert r["unresolved_positive"] == 1
    assert r["reference_unavailable"] == r["reference_indeterminate"] == 1
    with pytest.raises(ValueError,match="duplicate"):
        FindingPanel.model_validate(panel.model_dump() | {"rows":[*rows,rows[0]]})
    with pytest.raises(ValueError,match="conflicting|inconsistent"):
        FindingPanel.model_validate(panel.model_dump() | {"rows":[*rows,rows[0].model_copy(
            update={"model_id":"other","reference":"absent"})]})


@pytest.mark.parametrize("reverse",[False,True])
def test_findings_same_reference_availability_for_all_models(reverse):
    a = FindingPrediction(case_id="a",model_id="one",model_version="1",
                          finding="lesion",decision="absent",reference="present")
    b = a.model_copy(update={"model_id":"two","reference":None})
    rows = (b,a) if reverse else (a,b)
    with pytest.raises(ValueError,match="inconsistent"):
        FindingPanel(source="synthetic",ontology_version="1",findings=("lesion",),rows=rows)
