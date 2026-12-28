import hashlib
import json
from pathlib import Path


def test_frozen_mri_edit_agreement_report():
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root/"configs/M6_LOCK.json").read_text(encoding="utf-8"))
    assert lock["version"] == 1
    for name,digest in lock["files"].items():
        actual = hashlib.sha256((root/name).read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        assert actual == digest, f"locked M6 asset changed: {name}"
    report = json.loads((root/"benchmarks/m6_mri_edit_agreement.json").read_text(encoding="utf-8"))
    assert report["archive_sha256"] == lock["archive_sha256"]
    assert report["evaluated_pairs"] == report["unique_eligible_patients"] == 55
