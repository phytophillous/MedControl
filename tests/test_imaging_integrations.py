import numpy as np
import pytest

from medcontrol.integrations.imaging import evaluate_segmentation, load_nifti


AFFINE = np.diag([2., 1., 1., 1.])


def mri_masks():
    ref = np.zeros((4, 4, 4), dtype=int)
    ref[0, 0, 0] = ref[2, 0, 0] = 1
    pred = ref.copy()
    pred[2, 0, 0] = 0
    return ref, pred


def evaluate(ref, pred, **kwargs):
    return evaluate_segmentation(ref, pred, reference_affine=AFFINE,
                                 prediction_affine=AFFINE, **kwargs)


def test_synthetic_mri_and_foreground_hausdorff():
    ref, pred = mri_masks()
    result = evaluate(ref, pred)
    assert result["shape"] == (4, 4, 4)
    assert result["spacing_mm"] == (2., 1., 1.)
    assert result["by_class"][1] == dict(dice=pytest.approx(2/3), iou=.5, hausdorff=4,
                                        lesion_sensitivity=.5)
    empty = evaluate(ref*0, pred*0)["by_class"][1]
    assert all(value is None for value in empty.values())
    rotated = np.array([[0, -1, 0, 20], [2, 0, 0, 5], [0, 0, 1, -3], [0, 0, 0, 1]])
    assert evaluate_segmentation(ref, pred, reference_affine=rotated,
                                 prediction_affine=rotated)["by_class"] == result["by_class"]


def test_synthetic_vascular_multiclass_scores_and_axis_order():
    ref = np.zeros((3, 4, 5), dtype=int)
    ref[0, :, 0] = 1
    ref[1, 1:3, :] = 2
    prediction = ref.copy()
    prediction[1, 1, :] = 0
    scores = np.eye(3)[prediction]
    logits = scores * 8 - 3
    labels = evaluate(ref, prediction, n_classes=3)
    assert labels["by_class"][1]["dice"] == 1
    assert labels["by_class"][2]["dice"] == pytest.approx(2/3)
    assert evaluate(ref, scores, n_classes=3, prediction_kind="multiclass_probability",
                    class_axis=-1) == labels
    assert evaluate(ref, np.moveaxis(logits, -1, 0), n_classes=3,
                    prediction_kind="multiclass_logit", class_axis=0) == labels
    with pytest.raises(ValueError, match="axis"):
        evaluate(ref, scores, n_classes=3, prediction_kind="multiclass_probability")
    with pytest.raises(ValueError):
        evaluate(ref, scores, n_classes=3, prediction_kind="multiclass_probability", class_axis=0)
    with pytest.raises(ValueError, match="sum"):
        evaluate(ref, scores*.5, n_classes=3, prediction_kind="multiclass_probability", class_axis=-1)


def test_binary_threshold_and_invalid_representations():
    ref, pred = mri_masks()
    expected = evaluate(ref, pred)
    probabilities = np.where(pred, .8, .2)
    assert evaluate(ref, probabilities, prediction_kind="binary_probability", threshold=.5) == expected
    logits = np.where(pred, 2., -2.)
    assert evaluate(ref, logits[None], prediction_kind="binary_logit",
                    threshold=.5, class_axis=0) == expected
    with pytest.raises(ValueError, match="threshold"):
        evaluate(ref, probabilities, prediction_kind="binary_probability")
    with pytest.raises(ValueError, match="probabilities"):
        evaluate(ref, probabilities+1, prediction_kind="binary_probability", threshold=.5)
    with pytest.raises(ValueError, match="integer"):
        evaluate(ref, probabilities)
    with pytest.raises(ValueError, match="finite"):
        evaluate(ref, np.full(ref.shape, np.nan))
    with pytest.raises(ValueError):
        evaluate(ref, pred, classes=[1, 1])


def test_spatial_validation():
    ref, pred = mri_masks()
    with pytest.raises(ValueError, match="affine"):
        evaluate_segmentation(ref, pred)
    for off in ((0, 3, 1.), (0, 0, -2.), (1, 1, 2.)):
        other = AFFINE.copy()
        other[off[:2]] = off[2]
        with pytest.raises(ValueError, match="grids differ"):
            evaluate_segmentation(ref, pred, reference_affine=AFFINE, prediction_affine=other)
    for index, value in [((0, 1), .2), ((0, 0), 0.), ((3, 2), 1.), ((1, 1), np.nan)]:
        other = AFFINE.copy()
        other[index] = value
        with pytest.raises(ValueError):
            evaluate_segmentation(ref, pred, reference_affine=other, prediction_affine=other)
    with pytest.raises(ValueError, match="shapes"):
        evaluate(ref, pred[:-1])


def test_torch_external_tensor():
    torch = pytest.importorskip("torch")
    ref, pred = mri_masks()
    reference = torch.tensor(ref)
    logits = torch.tensor(np.where(pred, 2., -2.), requires_grad=True)
    assert evaluate(reference, logits, prediction_kind="binary_logit", threshold=.5) == evaluate(ref, pred)


def test_monai_meta_tensor():
    torch = pytest.importorskip("torch")
    monai = pytest.importorskip("monai")
    ref, pred = mri_masks()
    reference = monai.data.MetaTensor(torch.tensor(ref), affine=torch.tensor(AFFINE))
    prediction = monai.data.MetaTensor(torch.tensor(pred), affine=torch.tensor(AFFINE))
    result = evaluate_segmentation(reference, prediction)
    assert result == evaluate(ref, pred)
    reference_channels = torch.nn.functional.one_hot(torch.tensor(ref), num_classes=2).movedim(-1, 0)[None]
    predicted_channels = torch.nn.functional.one_hot(torch.tensor(pred), num_classes=2).movedim(-1, 0)[None]
    dice = monai.metrics.compute_dice(predicted_channels, reference_channels, include_background=False)
    iou = monai.metrics.compute_iou(predicted_channels, reference_channels, include_background=False)
    assert dice.item() == pytest.approx(result["by_class"][1]["dice"])
    assert iou.item() == pytest.approx(result["by_class"][1]["iou"])
    unlocated = monai.data.MetaTensor(torch.tensor(ref))
    with pytest.raises(ValueError, match="identity"):
        evaluate_segmentation(unlocated, unlocated)
    assert evaluate_segmentation(unlocated, unlocated, reference_affine=np.eye(4),
                                 prediction_affine=np.eye(4))["by_class"][1]["dice"] == 1
    lps = np.diag([-1, -1, 1, 1]) @ AFFINE
    prediction = monai.data.MetaTensor(torch.tensor(pred), affine=torch.tensor(lps), meta={"space": "LPS"})
    assert evaluate_segmentation(reference, prediction) == evaluate(ref, pred)
    with pytest.raises(ValueError, match="conflicts"):
        evaluate_segmentation(reference, prediction, prediction_affine=np.eye(4))
    del prediction.meta["space"]
    with pytest.raises(ValueError, match="metadata"):
        evaluate_segmentation(reference, prediction)


def test_nifti_grid_and_units(tmp_path):
    nib = pytest.importorskip("nibabel")
    ref, pred = mri_masks()
    paths = [tmp_path / name for name in ("ref.nii.gz", "pred.nii.gz")]
    for data, path in zip((ref, pred), paths):
        image = nib.Nifti1Image(data.astype(np.int16), AFFINE)
        image.header.set_xyzt_units("mm")
        image.set_qform(AFFINE, code=1)
        image.set_sform(AFFINE, code=1)
        nib.save(image, path)
    assert evaluate_segmentation(*(load_nifti(path) for path in paths)) == evaluate(ref, pred)
    image = nib.Nifti1Image(pred.astype(np.int16), AFFINE)
    nib.save(image, paths[1])
    with pytest.raises(ValueError, match="units"):
        load_nifti(paths[1])
    image.header.set_xyzt_units("mm")
    image.set_sform(AFFINE, code=0)
    image.set_qform(AFFINE, code=0)
    nib.save(image, paths[1])
    with pytest.raises(ValueError, match="coded"):
        load_nifti(paths[1])
    image.set_sform(AFFINE, code=1)
    different = AFFINE.copy()
    different[0, 3] = 2
    image.set_qform(different, code=1)
    nib.save(image, paths[1])
    with pytest.raises(ValueError, match="conflicting"):
        load_nifti(paths[1])
