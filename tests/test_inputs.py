"""Cross-format contract for predictions."""
import csv
import json

import pytest

from medcontrol.adapters import load
from medcontrol.core.schemas import Prediction

ROW = dict(case_id="s1", agent_id="a", model_version="01", task="demo",
           prediction=1, probability=0.8, reference_label=0)


@pytest.mark.parametrize("ext", ["csv", "json", "jsonl"])
def test_formats(tmp_path, ext):
    path = tmp_path / ("records." + ext)
    if ext == "csv":
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=ROW)
            writer.writeheader()
            writer.writerow(ROW)
    else:
        path.write_text(json.dumps(ROW if ext == "jsonl" else [ROW]))
    expected = load([Prediction(**ROW)], source="demo")
    assert load(path, source="demo").manifest == expected.manifest
    assert load([ROW], source="another").manifest != expected.manifest


@pytest.mark.parametrize("bad", [
    {"prediction": True}, {"prediction": 2}, {"case_id": " "}, {"model_version": ""},
    {"reference_label": -1}, {"probability": 1.01}, {"probability": float("nan")},
    {"timestamp": "2023-02-01"}, {"confidence": -0.5}, {"confidence": True},
    {"logit": 1}, {"unexpected": 0}, {"prediction": None},
])
def test_bad_row(bad):
    with pytest.raises(ValueError):
        load([ROW | bad], source="demo")


@pytest.mark.parametrize("rows", [
    [], [ROW, ROW], [ROW, ROW | dict(agent_id="b", reference_label=1)],
    [ROW, ROW | dict(case_id="s2", model_version="02")],
    [ROW, ROW | dict(task="other")],
])
def test_bad_group(rows):
    with pytest.raises(ValueError):
        load(rows, source="demo")


def test_csv_rejects_duplicate_headers(tmp_path):
    path = tmp_path / "demo.csv"
    path.write_text("case_id,case_id\na,b\n")
    with pytest.raises(ValueError, match="header"):
        load(path, source="demo")


def test_manifest_order():
    other = ROW | dict(agent_id="b", role="monitor")
    assert load([ROW, other]).manifest == load([other, ROW]).manifest
