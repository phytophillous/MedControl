"""Immutable records for one classification task per experiment."""
import hashlib
import json
from typing import Annotated, Literal, Self

from pydantic import (AfterValidator, AwareDatetime, BaseModel, BeforeValidator,
                      ConfigDict, Field, model_validator)


def _identifier(value: str) -> str:
    if not value or value.strip() != value or not value.isprintable():
        raise ValueError("use a non-empty identifier without surrounding whitespace")
    return value


def _number(value: object) -> object:
    if type(value) not in (int, float):
        raise ValueError("expected a number")
    return value


Name = Annotated[str, Field(strict=True, max_length=160), AfterValidator(_identifier)]
Unit = Annotated[float, Field(ge=0, le=1), BeforeValidator(_number)]
Label = Annotated[int, Field(strict=True, ge=0)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False,
                              hide_input_in_errors=True, revalidate_instances="always")


class Model(Record):
    agent_id: Name
    model_version: Name
    role: Literal["agent", "monitor"] = "agent"


class Prediction(Model):
    """One case and endpoint. Binary scores describe class 1."""
    case_id: Name
    task: Name
    label: Name = "target"
    n_classes: Annotated[int, Field(strict=True, ge=2, le=10000)] = 2
    prediction: Label
    reference_label: Label | None = None
    probability: Unit | None = None
    probabilities: tuple[Unit, ...] | None = None
    logit: Annotated[float, BeforeValidator(_number)] | None = None
    confidence: Unit | None = None
    uncertainty: Unit | None = None
    timestamp: AwareDatetime | None = None

    @model_validator(mode="after")
    def check(self) -> Self:
        if any(x is not None and x >= self.n_classes for x in
               (self.prediction, self.reference_label)):
            raise ValueError("label outside class range")
        if sum(x is not None for x in (self.probability, self.probabilities, self.logit)) > 1:
            raise ValueError("choose a single score representation")
        if self.n_classes != 2 and (self.probability is not None or self.logit is not None):
            raise ValueError("scalar scores require binary outcomes")
        if self.probabilities is not None and (len(self.probabilities) != self.n_classes
                                              or abs(sum(self.probabilities) - 1) > 1e-8):
            raise ValueError("probabilities must sum to one and match n_classes")
        return self

    @property
    def key(self) -> tuple[str, str, str]:
        return self.label, self.case_id, self.agent_id


class Experiment(Record):
    source: Name = "unspecified"
    rows: tuple[Prediction, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        seen, references, models, sizes = set(), {}, {}, {}
        for r in self.rows:
            if r.task != self.rows[0].task:
                raise ValueError("split different tasks into separate experiments")
            if r.key in seen:
                raise ValueError("duplicate prediction for case, label and model")
            seen.add(r.key)
            if sizes.setdefault(r.label, r.n_classes) != r.n_classes:
                raise ValueError("inconsistent class counts")
            model = (r.model_version, r.role)
            if models.setdefault(r.agent_id, model) != model:
                raise ValueError("model version or role changed within experiment")
            if r.reference_label is not None:
                if references.setdefault(r.key[:2], r.reference_label) != r.reference_label:
                    raise ValueError("conflicting references")
        return self

    @property
    def manifest(self) -> dict:
        digest = hashlib.sha256()
        for row in sorted(self.rows, key=lambda x: x.key):
            digest.update((json.dumps(row.model_dump(mode="json"), sort_keys=True) + "\n").encode())
        return dict(schema=1, source=self.source, task=self.rows[0].task, rows=len(self.rows),
                    sha256=digest.hexdigest(), models={r.agent_id: dict(version=r.model_version,
                    role=r.role) for r in self.rows})
