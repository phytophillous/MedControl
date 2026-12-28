import numpy as np
import pytest

pytest.importorskip("pydicom")

from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.pixels.utils import pack_bits
from pydicom.uid import ExplicitVRLittleEndian
from medcontrol.evaluation.dicom_seg import compare_dicom_seg


def _item(**fields):
    d = Dataset()
    for key,value in fields.items():
        setattr(d,key,value)
    return d


def _seg(slices, *, label="Lesion", shift=0, series="1.2.3.4"):
    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.SOPClassUID = "1.2.840.10008.5.1.4.1.1.66.4"
    ds.SegmentationType = "BINARY"
    ds.PatientID = "synthetic"
    ds.StudyInstanceUID = "1.2.3.1"
    ds.FrameOfReferenceUID = "1.2.3.2"
    ds.Rows = ds.Columns = 3
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = ds.BitsStored = 1
    ds.HighBit = ds.PixelRepresentation = 0
    ds.NumberOfFrames = len(slices)
    ds.SegmentSequence = [_item(SegmentNumber=1,SegmentLabel=label,
                                SegmentDescription="synthetic lesion")]
    ds.SharedFunctionalGroupsSequence = [_item(
        PlaneOrientationSequence=[_item(ImageOrientationPatient=[1,0,0,0,1,0])],
        PixelMeasuresSequence=[_item(SpacingBetweenSlices=2,PixelSpacing=[1,1])])]
    ds.ReferencedSeriesSequence = [_item(SeriesInstanceUID=series,
                                         ReferencedInstanceSequence=[
                                             _item(ReferencedSOPInstanceUID=f"1.2.3.5.{i+1}") for i in range(3)])]
    ds.PerFrameFunctionalGroupsSequence = [
        _item(SegmentIdentificationSequence=[_item(ReferencedSegmentNumber=1)],
              DerivationImageSequence=[_item(SourceImageSequence=[
                  _item(ReferencedSOPInstanceUID=f"1.2.3.5.{i+1}")])],
              PlanePositionSequence=[_item(ImagePositionPatient=[shift,0,2*i])])
        for i in slices]
    arr = np.zeros((len(slices),3,3),dtype=np.uint8)
    arr[:,1,1] = 1
    ds.PixelData = pack_bits(arr)
    return ds


def test_sparse_reordered_source_planes():
    ref = _seg([2,0])
    pred = _seg([0])
    result = compare_dicom_seg(ref,pred,expected_series="1.2.3.4")["by_segment"]["Lesion"]
    assert result["dice"] == pytest.approx(2/3)
    assert result["iou"] == result["lesion_sensitivity"] == .5
    assert result["hausdorff"] == 4
    assert result["reference_voxels"] == 2
    assert compare_dicom_seg(ref,_seg([0,2]))["by_segment"]["Lesion"]["dice"] == 1


def test_dicom_context_geometry_and_missing_segment():
    ref = _seg([2,0])
    with pytest.raises(ValueError,match="position"):
        compare_dicom_seg(ref,_seg([0],shift=1))
    with pytest.raises(ValueError,match="source series"):
        compare_dicom_seg(ref,_seg([0],series="1.2.3.9"))
    assert compare_dicom_seg(ref,_seg([0],label="other"))["by_segment"]["Lesion"] == {"status":"missing_segment"}
    with pytest.raises(ValueError,match="duplicate"):
        compare_dicom_seg(ref,_seg([0,0]))
    pred = _seg([0])
    ref.SegmentSequence[0].AnatomicRegionSequence = [_item(
        CodeValue="1",CodingSchemeDesignator="99SYNTH",CodeMeaning="synthetic region")]
    pred.SegmentSequence[0].AnatomicRegionSequence = [_item(
        CodeValue="2",CodingSchemeDesignator="99SYNTH",CodeMeaning="other synthetic region")]
    with pytest.raises(ValueError,match="semantics"):
        compare_dicom_seg(ref,pred)
