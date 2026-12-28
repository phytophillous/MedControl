"""Sparse, source-frame-aligned binary DICOM segmentation comparison."""
from dataclasses import dataclass
import math

import numpy as np

from ..imaging import masks


ATOL_MM = 1e-3
MAX_VOXELS = 32_000_000
MAX_FRAME_PIXELS = 128_000_000


@dataclass
class _Segmentation:
    shape: tuple[int,int]
    orientation: np.ndarray
    spacing: np.ndarray
    labels: dict[str,tuple]
    positions: dict[tuple[str,int | None],np.ndarray]
    frames: dict[tuple[str,tuple[str,int | None]],np.ndarray]


def _codes(segment, attribute):
    def identifier(code):
        return (str(code.get("CodingSchemeDesignator","")),str(code.get("CodingSchemeVersion","")),
                str(code.get("CodeValue",code.get("LongCodeValue",code.get("URNCodeValue","")))))
    modifiers = ("SegmentedPropertyTypeModifierCodeSequence","AnatomicRegionModifierSequence",
                 "PrimaryAnatomicStructureModifierSequence")
    return tuple((identifier(code),tuple(
        (name,tuple(identifier(item) for item in getattr(code,name,()))) for name in modifiers))
        for code in getattr(segment,attribute,()))


def _parse(ds):
    """Read binary frames with explicit single-source references and geometry."""
    if str(ds.SOPClassUID) != "1.2.840.10008.5.1.4.1.1.66.4" or ds.SegmentationType != "BINARY":
        raise ValueError("unsupported DICOM segmentation")
    shared = ds.SharedFunctionalGroupsSequence[0]
    orientation = np.asarray(shared.PlaneOrientationSequence[0].ImageOrientationPatient,float)
    measures = shared.PixelMeasuresSequence[0]
    spacing = np.asarray([float(measures.SpacingBetweenSlices),*map(float,measures.PixelSpacing)])
    if (orientation.shape != (6,) or not np.isfinite(orientation).all() or
            spacing.shape != (3,) or not np.isfinite(spacing).all() or (spacing<=0).any()):
        raise ValueError("invalid DICOM geometry")
    directions = orientation.reshape(2,3)
    if not np.allclose(directions@directions.T,np.eye(2),atol=1e-5,rtol=0):
        raise ValueError("nonorthogonal DICOM orientation")
    labels, numbers = {}, {}
    for segment in ds.SegmentSequence:
        name, number = str(segment.SegmentLabel),int(segment.SegmentNumber)
        if not name or name in labels or number in numbers:
            raise ValueError("ambiguous segment definition")
        labels[name] = (str(segment.get("SegmentDescription","")),
                        _codes(segment,"SegmentedPropertyCategoryCodeSequence"),
                        _codes(segment,"SegmentedPropertyTypeCodeSequence"),
                        _codes(segment,"AnatomicRegionSequence"),
                        _codes(segment,"PrimaryAnatomicStructureSequence"))
        numbers[number] = name
    series = ds.ReferencedSeriesSequence
    if len(series) != 1:
        raise ValueError("expected one referenced source series")
    allowed = {str(item.ReferencedSOPInstanceUID) for item in series[0].ReferencedInstanceSequence}
    shape = (int(ds.Rows),int(ds.Columns))
    groups = ds.PerFrameFunctionalGroupsSequence
    frame_count = int(ds.NumberOfFrames)
    if (min(shape) <= 0 or frame_count != len(groups) or frame_count <= 0 or
            frame_count*math.prod(shape) > MAX_FRAME_PIXELS):
        raise ValueError("invalid or oversized DICOM frame dimensions")
    array = np.asarray(ds.pixel_array)
    if array.ndim == 2:
        array = array[None,...]
    if array.shape != (len(groups),*shape) or len(groups) != int(ds.NumberOfFrames):
        raise ValueError("invalid DICOM frame dimensions")
    if not np.isin(array,[0,1]).all():
        raise ValueError("binary segmentation expected")
    positions, frames = {}, {}
    for frame, pixels in zip(groups,array):
        if "PlaneOrientationSequence" in frame or "PixelMeasuresSequence" in frame:
            raise ValueError("per-frame orientation or spacing unsupported")
        name = numbers.get(int(frame.SegmentIdentificationSequence[0].ReferencedSegmentNumber))
        derivation = frame.DerivationImageSequence
        if len(derivation)!=1 or len(derivation[0].SourceImageSequence)!=1 or name is None:
            raise ValueError("ambiguous segment or source frame")
        ref = derivation[0].SourceImageSequence[0]
        uid = str(ref.ReferencedSOPInstanceUID)
        frame_number = ref.get("ReferencedFrameNumber")
        if frame_number is not None:
            try:
                frame_number = int(frame_number)
            except (TypeError,ValueError):
                raise ValueError("ambiguous referenced frame") from None
            if frame_number < 1:
                raise ValueError("invalid referenced frame")
        key = (uid,frame_number)
        if uid not in allowed or (name,key) in frames:
            raise ValueError("duplicate or unreferenced source frame")
        position = np.asarray(frame.PlanePositionSequence[0].ImagePositionPatient,float)
        if position.shape!=(3,) or not np.isfinite(position).all():
            raise ValueError("invalid source plane position")
        if key in positions and not np.allclose(positions[key],position,atol=ATOL_MM,rtol=0):
            raise ValueError("inconsistent source plane position")
        positions[key] = position
        frames[name,key] = pixels.astype(bool,copy=False)
    return _Segmentation(shape,orientation,spacing,labels,positions,frames)


def _plane_indices(a,b):
    if (a.shape != b.shape or not np.allclose(a.orientation,b.orientation,atol=1e-6,rtol=0)
            or not np.allclose(a.spacing,b.spacing,atol=1e-5,rtol=1e-6)):
        raise ValueError("DICOM segmentation grids disagree")
    positions = dict(a.positions)
    for key,position in b.positions.items():
        if key in positions and not np.allclose(positions[key],position,atol=ATOL_MM,rtol=0):
            raise ValueError("paired source plane position mismatch")
        positions[key] = position
    if not positions:
        raise ValueError("no represented source planes")
    normal = np.cross(a.orientation[:3],a.orientation[3:])
    normal /= np.linalg.norm(normal)
    origin = min(positions.values(),key=lambda x:float(x@normal))
    indices = {}
    for key,position in positions.items():
        delta = position-origin
        index = int(round(float(delta@normal)/a.spacing[0]))
        if not np.allclose(delta,index*a.spacing[0]*normal,atol=ATOL_MM,rtol=0):
            raise ValueError("source planes do not form one regular lattice")
        indices[key] = index
    if min(indices.values())!=0 or len(set(indices.values()))!=len(indices):
        raise ValueError("ambiguous source planes")
    shape = (max(indices.values())+1,*a.shape)
    if math.prod(shape)>MAX_VOXELS:
        raise ValueError("segmentation lattice exceeds size limit")
    return indices,shape


def _cropped_masks(a,b,label,indices,shape):
    volumes = []
    for source in (a,b):
        volume = np.zeros(shape,dtype=bool)
        for (name,key),pixels in source.frames.items():
            if name==label:
                volume[indices[key]] = pixels
        volumes.append(volume)
    combined = volumes[0]|volumes[1]
    if not combined.any():
        return (np.zeros((1,1,1),bool),np.zeros((1,1,1),bool))
    # Distances and connected components within the union of foreground
    # bounding boxes are unchanged by removing common background margins.
    slices = []
    for axis in range(3):
        present = np.flatnonzero(combined.any(axis=tuple(i for i in range(3) if i!=axis)))
        slices.append(slice(int(present[0]),int(present[-1])+1))
    return tuple(v[tuple(slices)] for v in volumes)


def compare_dicom_seg(reference, prediction, *, expected_series: str | None = None) -> dict:
    """Compare declared binary segments on linked source planes in millimeters.

    The decoded datasets are caller-provided DICOM-SEG objects. Omitted planes
    inside a declared segment are zero. Missing segments are reported separately.
    Neither original slice identifiers nor patient metadata appear in the report.
    """
    try:
        if (not all(str(getattr(reference,name)).strip() for name in
                    ("FrameOfReferenceUID","StudyInstanceUID","PatientID")) or
                reference.FrameOfReferenceUID!=prediction.FrameOfReferenceUID or
                reference.StudyInstanceUID!=prediction.StudyInstanceUID or
                reference.PatientID!=prediction.PatientID):
            raise ValueError("paired DICOM context mismatch")
        series_a,series_b = (str(d.ReferencedSeriesSequence[0].SeriesInstanceUID)
                             for d in (reference,prediction))
        if series_a!=series_b or (expected_series is not None and series_a!=expected_series):
            raise ValueError("paired DICOM source series mismatch")
        a,b = _parse(reference),_parse(prediction)
    except (AttributeError,IndexError,TypeError):
        raise ValueError("required DICOM segmentation metadata unavailable") from None
    indices,shape = _plane_indices(a,b)
    results = {}
    for name in sorted(a.labels.keys()|b.labels.keys()):
        if name not in a.labels or name not in b.labels:
            results[name] = {"status":"missing_segment"}
            continue
        if a.labels[name]!=b.labels[name]:
            raise ValueError("paired segment semantics disagree")
        ref,pred = _cropped_masks(a,b,name,indices,shape)
        results[name] = {"status":"evaluated","reference_voxels":int(ref.sum()),
                         "prediction_voxels":int(pred.sum()),
                         **masks(ref,pred,spacing=a.spacing)}
    return {"by_segment":results,"spacing_mm":a.spacing.tolist()}
