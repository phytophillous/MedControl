# External imaging outputs

Use imaging.masks(reference, prediction, spacing=(1,1,1)) for aligned binary 3D brain MRI or vascular CTA/MRA masks. Supply actual voxel spacing in array-axis order. Verify orientation, affine and resolution upstream. tensor_array accepts NumPy arrays and already thresholded tensor-like PyTorch or MONAI outputs without importing either package. No weights or new clinical datasets are included. Preserve source license, site, scanner, preprocessing and patient split information separately.

Dice is twice intersection over summed foreground sizes. IoU divides intersection by union. Both are undefined for two empty masks. Symmetric Hausdorff uses all foreground points and is undefined when either set is empty. Lesion sensitivity counts reference face-connected components with any overlap. This permissive criterion needs a prespecified lesion definition for research.

For detection use imaging.boxes per class and image in descending confidence order. Freeze confidence and IoU thresholds on development data. Aggregate TP, FP and FN only within a common task. For structured vision-language findings freeze a finding ontology, mapping of negation and uncertainty, abstention rules and independent reference adjudication. Export categorical endpoints separately. Free-text report quality and clinical usefulness require their own reader study.
