"""Reproduce aggregate public MRI edit-agreement measurements from the pinned archive."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
from importlib.metadata import version
import json
from pathlib import Path
import zipfile

import numpy as np
import pydicom

from medcontrol.evaluation.dicom_seg import compare_dicom_seg
from medcontrol.statistics import bootstrap_mean


def run(archive: Path, config: dict) -> dict:
    md5, sha = hashlib.md5(),hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            md5.update(chunk)
            sha.update(chunk)
    if md5.hexdigest()!=config["archive_md5"]:
        raise ValueError("MRI archive checksum mismatch")
    collected = defaultdict(list)
    failures = Counter()
    qa_algorithm_tags = defaultdict(Counter)
    seen = set()
    paired = 0
    identical_pixel_data_pairs = 0
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        rows = list(csv.DictReader(io.TextIOWrapper(z.open("qa-results.csv"),encoding="utf-8-sig")))
        eligible = [r for r in rows if r["Validation"]=="True" and r["Reviewer"].lower().startswith("rad")]
        for row in eligible:
            # The versioned archive has a single reviewed row per patient. If a
            # future archive differs, require a new prespecified selection rule.
            if row["PatientID"] in seen:
                raise ValueError("multiple eligible records per patient")
            seen.add(row["PatientID"])
            paths = ("ai-segmentations-dcm/"+row["AISegmentation"],
                     "qa-segmentations-dcm/"+row["CorrectedSegmentation"])
            if any(path not in names for path in paths):
                failures["explicit_pair_unavailable"] += 1
                continue
            paired += 1
            try:
                pred,ref = [pydicom.dcmread(io.BytesIO(z.read(path))) for path in paths]
                if any(str(d.PatientID)!=row["PatientID"] or str(d.StudyInstanceUID)!=row["StudyInstanceUID"]
                       for d in (pred,ref)):
                    raise ValueError("QA record and DICOM context mismatch")
                result = compare_dicom_seg(ref,pred,expected_series=row["SeriesInstanceUID"])
                if set(result["by_segment"])-set(config["segments"]):
                    raise ValueError("unexpected segment definition")
            except (ValueError,TypeError,AttributeError,RuntimeError,KeyError,IndexError):
                # Do not log exceptions or DICOM identifiers from a public
                # medical-data archive. The aggregate rejection count is retained.
                failures["geometry_decode_or_context_rejected"] += 1
                continue
            identical_pixel_data_pairs += int(pred.PixelData == ref.PixelData)
            for segment in ref.SegmentSequence:
                tag = str(segment.get("SegmentAlgorithmType",""))
                if tag not in ("AUTOMATIC","SEMIAUTOMATIC","MANUAL"):
                    tag = "OTHER_OR_UNAVAILABLE"
                qa_algorithm_tags[str(segment.SegmentLabel)][tag] += 1
            for name in config["segments"]:
                collected[name].append(result["by_segment"].get(name,{"status":"missing_segment"}))
    summary = {}
    for name in config["segments"]:
        records = collected[name]
        evaluated = [r for r in records if r["status"]=="evaluated"]
        metrics = {}
        for metric in ("dice","iou","hausdorff","lesion_sensitivity"):
            values = [r[metric] for r in evaluated if r[metric] is not None]
            metrics[metric] = dict(defined=len(values),undefined=len(evaluated)-len(values),
                                   mean=float(np.mean(values)) if values else None,
                                   median=float(np.median(values)) if values else None,
                                   min=min(values) if values else None,max=max(values) if values else None,
                                   mean_ci95=(bootstrap_mean(values,config["seed"],config["bootstrap_resamples"])
                                              if len(values)>1 else None))
        summary[name] = dict(evaluated=len(evaluated),missing_segment=len(records)-len(evaluated),
                             both_empty=sum(r["reference_voxels"]==r["prediction_voxels"]==0 for r in evaluated),
                             identical_masks=sum(r["dice"]==1 or
                                                 r["reference_voxels"]==r["prediction_voxels"]==0
                                                 for r in evaluated),
                             qa_algorithm_tags=dict(qa_algorithm_tags[name]),
                             metrics=metrics)
    return dict(config=config,archive_sha256=sha.hexdigest(),qa_rows=len(rows),
                eligible_radiologist_rows=len(eligible),unique_eligible_patients=len(seen),
                explicit_pairs=paired,evaluated_pairs=len(eligible)-sum(failures.values()),
                identical_pixel_data_pairs=identical_pixel_data_pairs,
                rejected=dict(failures),by_segment=summary,
                environment={name:version(name) for name in ("medcontrol","numpy","scipy","pydicom")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("--config",type=Path,default=Path("configs/m6_mri_public.json"))
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    print(json.dumps(run(args.archive,config),indent=2,allow_nan=False))
