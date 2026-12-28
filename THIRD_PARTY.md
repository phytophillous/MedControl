# Third-party material

| File | Source | Terms |
|---|---|---|
| `dashboard/background.jpg`, also embedded in the built dashboard and the intro video | Photo supplied by the project owner as `pexels-diva-34818792.jpeg`; [Pexels image 34818792](https://images.pexels.com/photos/34818792/pexels-photo-34818792.jpeg). The image matches the provider copy. The supplied photographer credit is diva; the photo landing page could not be independently accessed. | [Pexels License](https://www.pexels.com/license/) permits use in applications and modification, subject to its restrictions on standalone resale, stock redistribution and implied endorsement. Photographer credit is optional under the license. The photo retains those terms. |
| `dashboard/cases/*.jpg`, `data/real_*.csv`, also embedded in the built dashboard and the intro video | NIH ChestX-ray14, NIH Clinical Center | No restrictions on use. Link to the NIH download site, cite Wang et al., CVPR 2017, acknowledge the NIH Clinical Center. See `docs/REAL_CASES.md` |
| Model scores in `data/` | TorchXRayVision DenseNet-121 weights (weights are not included) | Apache 2.0 |
| `benchmarks/m6_mri_edit_agreement.json` | Derived aggregate measurements from Van Oss, Murugesan, McCrumb and Soni, BAMF-AIMI image segmentations v2.0.2 | [CC BY 4.0 source record](https://zenodo.org/records/13244892), attribution in `docs/M6_IMAGING_RESULTS.md`. The source DICOM archive is kept in an ignored cache and is not redistributed. |
| Narration in the intro video | Kokoro-82M text-to-speech, voice `af_heart` | Apache 2.0 |
| Music in the intro video | Generated for this project with a short script | MIT, with the rest of the project |
| `dashboard/figtree.woff2`, also embedded in the built dashboard | Figtree font | SIL Open Font License, `dashboard/FIGTREE_LICENSE` |
| `figures/*.png`, `figures/*.pdf`, `docs/images/m7_research_lab.png` | Project-generated research plots and a screenshot of the synthetic Research Lab workspace | Project license, with underlying data attribution retained as applicable |

## Image provenance review

All 240 bundled NIH thumbnails correspond to the 120 patients selected by `scripts/make_thumbnails.py` from the saved test table. The images are resized to 176 by 176 pixels. The NIH Clinical Center is the data provider. [NIH source download](https://nihcc.app.box.com/v/ChestXray-NIHCC) and [dataset attribution requirements](https://docs.cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest).

Citation: Xiaosong Wang et al., *ChestX-ray8: Hospital-scale Chest X-ray Database and Benchmarks on Weakly-Supervised Classification and Localization of Common Thorax Diseases*, CVPR 2017, pp. 3462–3471. [Paper](https://arxiv.org/abs/1705.02315).

The Pexels asset is provided as part of the application. Its optional author credit is retained as supplied. The license and source-image identity were verified; the photographer's profile remains independently unconfirmed. The repository's MIT terms cover project-owned work.
