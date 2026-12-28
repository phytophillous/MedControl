"""Evaluate external 3D segmentation outputs on explicit, registered grids.

Affines map spatial array indices in their declared order to RAS millimetres.
This integration accepts orthogonal grids, including rotated and reflected
orientations. It does not resample, infer alignment from array shape, or run a
model. Tensor and NIfTI dependencies are optional.
"""
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from scipy.special import expit

from ..imaging import masks, tensor_array


AFFINE_TOLERANCE = 1e-5
PredictionKind = Literal["labels", "binary_probability", "binary_logit",
                         "multiclass_probability", "multiclass_logit"]


def _affine(value) -> np.ndarray:
    matrix = tensor_array(value)
    if matrix.shape != (4, 4) or matrix.dtype.kind not in "iuf":
        raise ValueError("require a real 4x4 voxel-to-world affine")
    matrix = matrix.astype(float)
    if (not np.isfinite(matrix).all()
            or not np.allclose(matrix[3], [0, 0, 0, 1], atol=1e-8, rtol=0)):
        raise ValueError("invalid homogeneous affine")
    spacing = np.linalg.norm(matrix[:3, :3], axis=0)
    if not np.isfinite(spacing).all() or np.any(spacing <= 0):
        raise ValueError("require finite, nonzero voxel spacing")
    axes = matrix[:3, :3] / spacing
    if not np.allclose(axes.T @ axes, np.eye(3), atol=AFFINE_TOLERANCE, rtol=0):
        raise ValueError("sheared or singular grid is unsupported")
    return matrix


def _same_grid(first: np.ndarray, second: np.ndarray) -> bool:
    # Absolute tolerance in millimetres, independent of world-coordinate offset.
    first_spacing = np.linalg.norm(first[:3, :3], axis=0)
    second_spacing = np.linalg.norm(second[:3, :3], axis=0)
    return bool(
        np.allclose(first, second, rtol=0, atol=AFFINE_TOLERANCE)
        and np.allclose(first_spacing, second_spacing, rtol=AFFINE_TOLERANCE, atol=0)
        and np.allclose(first[:3, :3] / first_spacing, second[:3, :3] / second_spacing,
                        rtol=0, atol=AFFINE_TOLERANCE)
    )


@dataclass(frozen=True)
class SpatialVolume:
    """A local NIfTI volume. Its first three axes are the spatial axes."""
    data: np.ndarray
    affine: tuple[tuple[float, ...], ...]

    def __post_init__(self):
        if self.data.ndim not in (3, 4):
            raise ValueError("NIfTI must contain three spatial axes and at most one class axis")
        _affine(self.affine)


def load_nifti(path: str | Path) -> SpatialVolume:
    """Read an explicitly encoded NIfTI grid, converting known units to mm.

    A valid coded sform or qform is required. Conflicting coded transforms are
    rejected rather than relying on a library's precedence rule.
    """
    try:
        import nibabel as nib
    except ImportError:
        raise RuntimeError("install the optional nibabel dependency") from None
    image = nib.load(str(path))
    if not isinstance(image, (nib.Nifti1Image, nib.Nifti2Image)):
        raise ValueError("expected a NIfTI image")
    unit, _ = image.header.get_xyzt_units()
    scales = {"mm": 1.0, "meter": 1000.0, "micron": .001}
    if unit not in scales:
        raise ValueError("explicit NIfTI spatial units required")
    transforms = [matrix for matrix, code in (image.get_sform(coded=True),
                                               image.get_qform(coded=True)) if code > 0]
    if not transforms:
        raise ValueError("explicit coded NIfTI affine required")
    grids = []
    for transform in transforms:
        matrix = np.asarray(transform, dtype=float).copy()
        matrix[:3] *= scales[unit]
        grids.append(_affine(matrix))
    if any(not _same_grid(grids[0], matrix) for matrix in grids[1:]):
        raise ValueError("conflicting NIfTI spatial transforms")
    return SpatialVolume(data=np.asanyarray(image.dataobj),
                         affine=tuple(tuple(row) for row in grids[0]))


def _volume(value, explicit_affine, *, class_axis: int | None):
    metadata = None
    if isinstance(value, SpatialVolume):
        if value.data.ndim == 4 and class_axis not in (3, -1):
            raise ValueError("NIfTI class axis must follow the three spatial axes")
        metadata = _affine(value.affine)
        value = value.data
    elif hasattr(value, "as_tensor") and hasattr(value, "meta"):
        # MONAI MetaTensor exposes a voxel-to-world affine and a RAS/LPS space.
        # MONAI inserts identity when no affine is provided, so an identity
        # grid without provenance requires independent caller confirmation.
        meta = value.meta
        if "affine" not in meta or "space" not in meta:
            raise ValueError("MONAI requires affine and coordinate-space metadata")
        metadata = _affine(meta["affine"])
        if (explicit_affine is None and np.array_equal(metadata, np.eye(4))
                and "original_affine" not in meta):
            raise ValueError("identity MONAI grid requires an explicit affine or original affine metadata")
        space = str(meta["space"])
        if space == "LPS":
            metadata = np.diag([-1, -1, 1, 1]) @ metadata
        elif space != "RAS":
            raise ValueError("unsupported MONAI coordinate space")
    matrix = _affine(explicit_affine) if explicit_affine is not None else metadata
    if matrix is None:
        raise ValueError("explicit voxel-to-world affine required")
    if metadata is not None and not _same_grid(matrix, metadata):
        raise ValueError("explicit affine conflicts with volume metadata")
    array = tensor_array(value)
    if array.dtype.kind not in "biuf" or not np.isfinite(array).all() or not array.size:
        raise ValueError("require nonempty, finite numeric volume")
    return array, matrix


def _labels(array: np.ndarray, n_classes: int) -> np.ndarray:
    if (array.ndim != 3 or np.any(array < 0) or np.any(array >= n_classes)
            or np.any(array != np.floor(array))):
        raise ValueError("require three-dimensional integer-valued class labels")
    return array.astype(np.int64)


def _class_axis(array: np.ndarray, axis: int | None, classes: int) -> np.ndarray:
    if array.ndim != 4 or type(axis) is not int or not -4 <= axis < 4:
        raise ValueError("explicit valid class axis required for four-dimensional scores")
    if array.shape[axis] != classes:
        raise ValueError("class axis size does not match expected classes")
    return np.moveaxis(array, axis, 0)


def _prediction_labels(array: np.ndarray, kind: PredictionKind, n_classes: int,
                       threshold: float | None, class_axis: int | None) -> np.ndarray:
    if kind == "labels":
        if class_axis is not None or threshold is not None:
            raise ValueError("hard labels require neither threshold nor class axis")
        return _labels(array, n_classes)
    if kind in ("binary_probability", "binary_logit"):
        if (n_classes != 2 or type(threshold) not in (int, float)
                or not np.isfinite(threshold) or not 0 <= threshold <= 1):
            raise ValueError("binary scores require two classes and an explicit probability threshold")
        if class_axis is not None:
            array = _class_axis(array, class_axis, 1)[0]
        if array.ndim != 3:
            raise ValueError("binary scores require three spatial axes")
        if kind == "binary_probability" and (np.any(array < 0) or np.any(array > 1)):
            raise ValueError("probabilities must lie in [0, 1]")
        scores = expit(array.astype(float)) if kind == "binary_logit" else array
        return (scores >= threshold).astype(np.int64)
    if kind in ("multiclass_probability", "multiclass_logit"):
        if threshold is not None:
            raise ValueError("multiclass scores use argmax")
        scores = _class_axis(array, class_axis, n_classes)
        if kind == "multiclass_probability":
            if (np.any(scores < 0) or np.any(scores > 1)
                    or not np.allclose(scores.sum(axis=0, dtype=float), 1, atol=1e-5, rtol=0)):
                raise ValueError("multiclass probabilities must sum to one per voxel")
        # Argmax of logits is the argmax of softmax probabilities. Ties use the
        # lowest class index, matching NumPy's explicit tie convention.
        return np.argmax(scores, axis=0)
    raise ValueError("unknown prediction representation")


def evaluate_segmentation(reference, prediction, *, reference_affine=None, prediction_affine=None,
                          n_classes: int = 2, prediction_kind: PredictionKind = "labels",
                          threshold: float | None = None, class_axis: int | None = None,
                          classes: Sequence[int] | None = None) -> dict:
    """Return foreground per-class Dice, IoU, Hausdorff and lesion sensitivity.

    Reference is an integer-valued 3D label map. Predictions are hard labels,
    binary class-1 probabilities/logits (threshold in probability units), or
    class-indexed multiclass scores. A singleton binary channel or a multiclass
    channel requires an explicit class axis. Distances are in millimetres.
    """
    if type(n_classes) is not int or not 2 <= n_classes <= 10000:
        raise ValueError("class count must be an integer in 2..10000")
    selected = tuple(range(1, n_classes)) if classes is None else tuple(classes)
    if (not selected or any(type(c) is not int or not 0 <= c < n_classes for c in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("evaluate unique class indices within the declared range")
    truth, reference_grid = _volume(reference, reference_affine, class_axis=None)
    outputs, prediction_grid = _volume(prediction, prediction_affine, class_axis=class_axis)
    if not _same_grid(reference_grid, prediction_grid):
        raise ValueError("prediction and reference voxel-to-world grids differ")
    truth = _labels(truth, n_classes)
    predicted = _prediction_labels(outputs, prediction_kind, n_classes, threshold, class_axis)
    if truth.shape != predicted.shape:
        raise ValueError("prediction and reference spatial shapes differ")
    spacing = tuple(float(s) for s in np.linalg.norm(reference_grid[:3, :3], axis=0))
    return dict(shape=truth.shape, spacing_mm=spacing, affine=reference_grid.tolist(),
                by_class={c: masks(truth == c, predicted == c, spacing=spacing) for c in selected})
