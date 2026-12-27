"""Local adapters for UTF-8 files and Python predictions."""
import csv
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from ..core.schemas import Experiment, Prediction

Rows = Iterable[Prediction | dict]


class Adapter(Protocol):
    """External models supply records without importing an imaging framework."""
    def predictions(self) -> Rows: ...


def _unique(items: list) -> dict:
    if len(dict(items)) != len(items):
        raise ValueError("duplicate JSON field")
    return dict(items)


def _file(path: Path) -> Rows:
    ext = path.suffix.lower()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if ext == ".json":
            rows = json.load(stream, object_pairs_hook=_unique)
            if not isinstance(rows, list):
                raise ValueError("expected an array of records")
            yield from rows
        elif ext == ".jsonl":
            for line in stream:
                yield json.loads(line, object_pairs_hook=_unique)
        elif ext == ".csv":
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames or []
            if not fields or len(set(fields)) != len(fields) or not set(fields) <= Prediction.model_fields.keys():
                raise ValueError("invalid or duplicate CSV header")
            text = {"case_id", "task", "label", "agent_id", "role", "model_version", "timestamp"}
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError("incorrect CSV row width")
                yield {k: v if k in text else json.loads(v) for k, v in row.items() if v != ""}
        else:
            raise ValueError("expected CSV, JSON or JSONL")


def load(data: str | Path | Rows, *, source: str = "unspecified") -> Experiment:
    """Validate all rows. Keep paths and raw prediction values out of errors."""
    records = _file(Path(data)) if isinstance(data, (str, Path)) else data
    rows = []
    try:
        for record in records:
            rows.append(Prediction.model_validate(record))
    except (ValueError, csv.Error) as exc:
        if hasattr(exc, "errors"):
            issue = exc.errors(include_input=False)[0]
            detail = str(issue["loc"][0]) if issue["loc"] and issue["loc"][0] in Prediction.model_fields else "schema"
            detail += " " + issue["type"]
        elif isinstance(exc, json.JSONDecodeError):
            detail = "invalid JSON or numeric field"
        else:
            detail = str(exc)
        raise ValueError(f"record {len(rows)+1}: {detail}") from None
    return Experiment(rows=tuple(rows), source=source)
