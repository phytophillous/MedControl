# External imaging outputs

## M6 integrations and evaluation

The optional imaging extra adds actual CPU PyTorch, MONAI and NiBabel interoperability, without training or inference. Use integration functions in `medcontrol.integrations.imaging` for explicitly aligned 3D arrays, tensors, MONAI MetaTensor or coded NIfTI volumes. The user must specify whether outputs are hard labels, binary probabilities/logits or multiclass logits/probabilities. Binary thresholds are in probability units. Multiclass outputs require the class axis and use argmax. Grids must agree in shape, world-space direction, origin and millimeter voxel spacing. The adapter rejects ambiguous, missing or sheared geometry and performs no resampling. MONAI RAS/LPS metadata is normalized. NIfTI qform/sform disagreement is rejected. Supply an explicit affine to confirm a default identity grid.

```python
from medcontrol.integrations.imaging import load_nifti, evaluate_segmentation

reference = load_nifti("reference.nii.gz")
prediction = load_nifti("prediction.nii.gz")
results = evaluate_segmentation(reference, prediction, n_classes=3)
print(results["by_class"])
```

Classes default to foreground and are evaluated separately. For overlapping regions (as in certain tumor tasks), use independently declared binary channels rather than collapsing them into mutually exclusive labels. Per-class metrics reuse the original definitions below. PyTorch and MONAI parity was checked against native MONAI Dice and IoU on a known nonempty binary tensor.

The new `medcontrol.evaluation.detection` module evaluates explicit case and class panels of 2D or 3D axis-aligned boxes in a common declared voxel or millimeter frame. Each prediction has a unit-interval ranking score. Greedy one-to-one matching occurs within the same case and class at a fixed IoU threshold. Average precision is stepwise precision weighted by recall increase across equal-score groups. The report includes thresholded TP/FP/FN, precision, recall, F1, false positives per case and the score curve. No reference objects makes AP undefined. Include fully annotated cases only; an empty reference tuple represents an observed negative case, while unavailable annotations must be tracked outside the panel. Match thresholds and box coordinate conventions must be frozen before evaluation.

The `medcontrol.evaluation.findings` module evaluates external VLM or agent outputs under a versioned finding ontology. Every case/model/finding combination must explicitly provide present, absent, uncertain, abstain or missing. All models must have the same reference availability and label for each case/finding; references may be indeterminate or unavailable. Coverage and selective risk use distinct denominators. Unresolved positives are reported separately from false negative decisions. These are structured finding metrics, not free-text report quality or clinical performance metrics.

Run `python examples/m6_multimodal.py` for known synthetic tensor, vascular, detection and structured finding examples. Use approved synthetic aliases in all examples and manifests.

## Original imaging definitions

Use imaging.masks(reference, prediction, spacing=(1,1,1)) for aligned binary 3D brain MRI or vascular CTA/MRA masks. Supply actual voxel spacing in array-axis order. Verify orientation, affine and resolution upstream. tensor_array accepts NumPy arrays and already thresholded tensor-like PyTorch or MONAI outputs without importing either package. No weights or new clinical datasets are included. Preserve source license, site, scanner, preprocessing and patient split information separately.

Dice is twice intersection over summed foreground sizes. IoU divides intersection by union. Both are undefined for two empty masks. Symmetric Hausdorff uses all foreground points and is undefined when either set is empty. Lesion sensitivity counts reference face-connected components with any overlap. This permissive criterion needs a prespecified lesion definition for research.

For detection use imaging.boxes per class and image in descending confidence order. Freeze confidence and IoU thresholds on development data. Aggregate TP, FP and FN only within a common task. For structured vision-language findings freeze a finding ontology, mapping of negation and uncertainty, abstention rules and independent reference adjudication. Export categorical endpoints separately. Free-text report quality and clinical usefulness require their own reader study.
