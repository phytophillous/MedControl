"""Structured finding evaluation for external vision-language and agent outputs."""
from collections import Counter, defaultdict
from typing import Literal, Self

from pydantic import Field, model_validator

from ..core.schemas import Name, Record, Unit


Decision = Literal["present","absent","uncertain","abstain","missing"]
Reference = Literal["present","absent","indeterminate"]


class FindingPrediction(Record):
    case_id: Name
    model_id: Name
    model_version: Name
    finding: Name
    decision: Decision
    reference: Reference | None = None
    confidence: Unit | None = None


class FindingPanel(Record):
    source: Name
    ontology_version: Name
    findings: tuple[Name,...] = Field(min_length=1)
    rows: tuple[FindingPrediction,...] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        keys, references, versions, cases = set(), {}, {}, set()
        if len(set(self.findings)) != len(self.findings):
            raise ValueError("unique finding ontology required")
        for r in self.rows:
            key = (r.case_id,r.finding,r.model_id)
            if key in keys or r.finding not in self.findings:
                raise ValueError("duplicate prediction or unknown finding")
            keys.add(key)
            cases.add(r.case_id)
            if versions.setdefault(r.model_id,r.model_version) != r.model_version:
                raise ValueError("model version changed within panel")
            if references.setdefault(key[:2],r.reference) != r.reference:
                raise ValueError("inconsistent finding reference")
        if len(keys) != len(cases)*len(versions)*len(self.findings):
            raise ValueError("complete panel required; use explicit missing decisions")
        return self


def _ratio(n,d):
    return n/d if d else None


def evaluate_findings(panel: FindingPanel) -> dict:
    """Describe decided findings and unresolved positive references separately.

    No text generation metric or automatic conversion of uncertainty to a
    negative label is performed. Confidence is retained only as metadata.
    """
    panel = FindingPanel.model_validate(panel)
    groups = defaultdict(list)
    for r in panel.rows:
        groups[r.model_id,r.finding].append(r)
    models = {}
    for (model,finding), rows in groups.items():
        known = [r for r in rows if r.reference in ("present","absent")]
        decided = [r for r in rows if r.decision in ("present","absent")]
        paired = [r for r in known if r.decision in ("present","absent")]
        errors = sum(r.decision != r.reference for r in paired)
        positives = sum(r.reference=="present" for r in paired)
        negatives = len(paired)-positives
        tp = sum(r.decision==r.reference=="present" for r in paired)
        tn = sum(r.decision==r.reference=="absent" for r in paired)
        statuses = Counter(r.decision for r in rows)
        models.setdefault(model,{"version":rows[0].model_version,"findings":{}})["findings"][finding] = dict(
            total=len(rows), labeled=len(known), decided=len(decided), labeled_decided=len(paired),
            statuses={s:statuses[s] for s in ("present","absent","uncertain","abstain","missing")},
            coverage=len(decided)/len(rows), labeled_coverage=_ratio(len(paired),len(known)),
            selective_risk=_ratio(errors,len(paired)), sensitivity_decided=_ratio(tp,positives),
            specificity_decided=_ratio(tn,negatives),
            unresolved_positive=sum(r.reference=="present" and r.decision not in ("present","absent")
                                    for r in rows),
            reference_unavailable=sum(r.reference is None for r in rows),
            reference_indeterminate=sum(r.reference=="indeterminate" for r in rows))
    return dict(source=panel.source,ontology_version=panel.ontology_version,
                findings=list(panel.findings),models=models)
