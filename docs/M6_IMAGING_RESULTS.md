# M6 imaging evaluation and provenance

## Public brain MRI evaluation

Source: Van Oss, J., Murugesan, G. K., McCrumb, D. and Soni, R., BAMF Health, *Image segmentations produced by BAMF under the AIMI Annotations initiative*, version 2.0.2 (2024). [Zenodo record](https://zenodo.org/records/13244892), DOI 10.5281/zenodo.13244892. The record is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The brain archive contains DICOM-SEG outputs derived from the UPENN-GBM imaging collection. The source describes nnU-Net-based segmentation models and radiologist grading and corrections. See the [associated paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12307902/) and [source project](https://github.com/bamf-health/aimi-brain-mr).

The pinned archive brain-mr.zip is 40,125,460 bytes, MD5 61ea0e3e3bca0ed181421b92c7d51a64 and SHA-256 ca0f1e23b07a287282e27ea1707fb07b36c5951ee450b406910652b5818c9ca5. Downloaded to the ignored local cache. No original masks, images, patient identifiers, reviewer identifiers, filenames or clinical comments are committed or exported. The aggregate output includes attribution and the archive digest.

The archive QA table contains 2,164 series from 541 patients. The fixed selection in configs/m6_mri_public.json selects Validation=True and radiologist reviewer-role prefix, requiring both linked files to exist. It yielded 55 distinct eligible patients and 55 explicitly linked pairs. All 55 passed geometry, source reference and context validation. The associated publication's reported review count differs; the figures here describe the pinned archive and declared selection only. No training, threshold tuning or inference was performed. No case is assumed to have an independent blind reference.

The estimand is **agreement between the automatic output and the corresponding masks in radiologist-reviewed QA files linked as corrections**. The reviewer had access to the model output. Unchanged masks and reviewer anchoring can inflate agreement relative to independent reference performance. All 55 Necrosis and Edema channels in the QA files are tagged SEMIAUTOMATIC, while all 53 declared Enhancing Lesion QA channels are tagged AUTOMATIC, even though 23 of those masks differ from the AI mask. The source data do not establish that every QA channel was manually edited. Twenty-four pairs had identical raw pixel data.

## Spatial reconstruction

The DICOM adapter requires binary SEG with a matching patient, study, source series and frame of reference, consistent row and column directions, spacing and dimensions. Each frame identifies one declared segment and one source SOP instance or frame. Frames are aligned by source key and verified patient-space position, not by stored frame order. The union of observed source planes must lie on a regular orthogonal lattice. Empty omitted planes are filled only within a declared segment; an undeclared segment is recorded as missing. Shared background margins may be cropped without changing foreground distances or connected components. Overlapping segment channels remain separate. The actual segment labels and coded semantics are compared instead of imposing an assumed tumor-class mapping.

The checked-in [aggregate report](../benchmarks/m6_mri_edit_agreement.json) contains the following measured agreement values. [M6_LOCK.json](../configs/M6_LOCK.json) freezes the evaluation code, configuration and saved aggregate report; a regression test checks them without downloading the archive.

| Declared segment | Evaluated patients | Mean Dice | 95% bootstrap interval for mean Dice | Mean IoU | Mean foreground Hausdorff (mm) |
|---|---:|---:|---:|---:|---:|
| Necrosis | 55 | 0.9625 | 0.9147–0.9959 | 0.9548 | 2.3763 |
| Edema | 55 | 0.9738 | 0.9522–0.9909 | 0.9574 | 5.9691 |
| Enhancing Lesion | 53 | 0.9537 | 0.9143–0.9846 | 0.9329 | 8.4972 |

Two paired records were excluded from Enhancing Lesion metrics because the segment was absent from at least one declaration. No absent segment was treated as a predicted negative. Identical aligned masks numbered 40, 28 and 30 respectively. Minimum Dice values were approximately 0.115, 0.557 and 0.302, showing that the mean can conceal substantial differences. The report also includes component-overlap fraction (the permissive existing lesion-sensitivity convention), defined/undefined counts and extrema. Each mean is patient-weighted over the defined subset for that specific segment. Percentile intervals use 5,000 patient-level bootstrap draws with seed 7601 and describe variability conditional on the selected QA sample. They do not address label dependence or model training overlap. The independent AI reviewer reproduced all mean Dice values using sparse source UID accumulation and checked physical foreground Hausdorff distances against an independent nearest-neighbor calculation; absolute differences between mean distances were below 2.2e-7 mm per region.

Run after installing the imaging extra:

```bash
python examples/m6_mri_edit_agreement.py data/cache/m6/brain-mr.zip
```

Obtain the exact public archive from the source record. The example verifies its checksum before evaluation, and exports aggregate results only. The repository does not redistribute the source DICOM archive. The generic DICOM comparison API returns segment labels, so use approved deidentified ontology labels and an allowlist before exporting results. The actual M6 example uses the fixed three-label allowlist.

## CTA/MRA, detection and vision-language work

Synthetic multiclass vascular masks, physical voxel spacing, score axes, 3D bounding-box detection and structured finding records are exercised by the optional tests and [synthetic example](../examples/m6_multimodal.py). The detection module provides per-class average precision and false positives per case. Structured finding panels require an identical reference and reference availability across models. They retain missing outputs, uncertainty and abstentions separately.

The [TopBrain data record](https://zenodo.org/records/16623496) provides paired CTA/MRA vessel references with usage terms that must be checked before use, and its [model Docker archive](https://zenodo.org/records/21959166) provides inference implementations. The reviewed source does not establish a matched precomputed external prediction and independent reference panel. No large vascular dataset or inference container was downloaded. A real vascular comparison requires appropriately licensed, externally generated predictions and an appropriate patient-separated evaluation cohort. A raw reference-only training dataset is insufficient to evaluate a model.

This work expands evaluation of external outputs. Clinical diagnostic performance, independent reader agreement, patient-level external validity, and actual CTA/MRA or histopathology clinical model evaluation remain open. No unlicensed patient data, new clinical claims or vision-language model-generated reports were introduced.
