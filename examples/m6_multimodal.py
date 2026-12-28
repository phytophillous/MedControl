"""Synthetic external outputs for MRI, vascular imaging and structured findings."""
import json

import numpy as np
import torch
from monai.data import MetaTensor

from medcontrol.evaluation.detection import Box, Detection, DetectionCase, DetectionPanel, evaluate_detection
from medcontrol.evaluation.findings import FindingPanel, FindingPrediction, evaluate_findings
from medcontrol.integrations.imaging import evaluate_segmentation


def main():
    grid = np.diag([2.,1.,1.,1.])
    ref = np.zeros((4,4,4),dtype=int)
    ref[0,0,0] = ref[2,0,0] = 1
    logits = np.where(ref,2.,-2.)
    logits[2,0,0] = -2
    mri = evaluate_segmentation(torch.tensor(ref),torch.tensor(logits),
                                 reference_affine=grid,prediction_affine=grid,
                                 prediction_kind="binary_logit",threshold=.5)
    ref[1,1:3,1:3] = 2
    pred = ref.copy()
    pred[1,1,1:3] = 0
    vascular = evaluate_segmentation(MetaTensor(torch.tensor(ref),affine=torch.tensor(grid)),
                                      MetaTensor(torch.tensor(pred),affine=torch.tensor(grid)),
                                      n_classes=3)
    lesion = Box(class_id="lesion",bounds=(0,0,0,3,3,3))
    detection = evaluate_detection(DetectionPanel(
        source="synthetic",task="vascular_detection",model_version="demo",
        frame="millimeter",dimensions=3,classes=("lesion",),
        cases=(DetectionCase(case_id="synthetic-a",reference=(lesion,),
                             predictions=(Detection(**lesion.model_dump(),score=.8),)),)))
    findings = evaluate_findings(FindingPanel(
        source="synthetic",ontology_version="demo",findings=("finding",),
        rows=(FindingPrediction(case_id="synthetic-a",model_id="demo",model_version="1",
                                finding="finding",decision="uncertain",reference="present"),)))
    print(json.dumps(dict(mri=mri,vascular=vascular,detection=detection,findings=findings),
                     indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
