"""Plaintext aggregation for synthetic, patient-disjoint site cohorts.

Only aggregate counts cross the site boundary. The coordinator cannot verify
patient disjointness or the accuracy of counts supplied by sites.
"""
import json
import math
from collections.abc import Iterable
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from .core.schemas import Experiment, Model, Name, Prediction, Record
from .evidence import dependence


Count = Annotated[int, Field(strict=True, ge=0)]


class SiteCohort(Record):
    site_id: Name
    cohort_id: Name


class RoundContract(Record):
    schema_version: Literal[1] = 1
    round_id: Name
    task: Name
    endpoint: Name
    first: Model
    second: Model
    class_mapping: tuple[Name, ...] = Field(min_length=2, max_length=10000)
    reference_definition: Name
    missing_policy: Literal["both_present_and_labeled"] = "both_present_and_labeled"
    expected_sites: tuple[SiteCohort, ...] = Field(min_length=1)

    @field_validator("schema_version", mode="before")
    @classmethod
    def version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema version must be an integer")
        return value

    @model_validator(mode="after")
    def unique(self) -> Self:
        if self.first.agent_id == self.second.agent_id:
            raise ValueError("the two model aliases must be distinct")
        if len(set(self.class_mapping)) != len(self.class_mapping):
            raise ValueError("class names must be distinct and ordered by integer label")
        for field in ("site_id", "cohort_id"):
            if len({getattr(site, field) for site in self.expected_sites}) != len(self.expected_sites):
                raise ValueError("expected site and cohort identifiers must each be unique")
        return self


class PairCounts(Record):
    """Missing-reference counts apply only to jointly present cases."""
    union_cases: Count
    matched: Count
    labeled: Count
    excluded: Count
    first_only: Count
    second_only: Count
    missing_first_reference: Count
    missing_second_reference: Count
    missing_both_references: Count
    missing_either_reference: Count
    neither_wrong: Count
    second_wrong_only: Count
    first_wrong_only: Count
    both_wrong: Count
    disagreement: Count
    same_wrong_answer: Count

    @model_validator(mode="after")
    def reconcile(self) -> Self:
        if self.excluded != self.union_cases - self.labeled:
            raise ValueError("included and excluded counts must reconcile")
        if self.missing_either_reference != self.matched - self.labeled:
            raise ValueError("missing reference count must reconcile")
        if self.union_cases != self.matched + self.first_only + self.second_only:
            raise ValueError("union and presence counts must reconcile")
        if self.missing_both_references > min(self.missing_first_reference,
                                               self.missing_second_reference):
            raise ValueError("both missing count exceeds a missing reference marginal")
        if self.matched != (self.labeled + self.missing_first_reference
                            + self.missing_second_reference - self.missing_both_references):
            raise ValueError("matched and missing reference counts must reconcile")
        if self.labeled != (self.neither_wrong + self.second_wrong_only
                            + self.first_wrong_only + self.both_wrong):
            raise ValueError("error table and labeled count must reconcile")
        if self.same_wrong_answer > self.both_wrong:
            raise ValueError("same wrong answer count exceeds both wrong")
        labeled_disagreement = (self.first_wrong_only + self.second_wrong_only
                                + self.both_wrong - self.same_wrong_answer)
        if not labeled_disagreement <= self.disagreement <= (
                labeled_disagreement + self.missing_either_reference):
            raise ValueError("disagreement count is incompatible with labeled outcomes")
        return self


class SiteSummary(Record):
    contract: RoundContract
    site: SiteCohort
    counts: PairCounts

    @model_validator(mode="after")
    def compatible(self) -> Self:
        if self.site not in self.contract.expected_sites:
            raise ValueError("site or cohort not declared in round")
        if (len(self.contract.class_mapping) == 2
                and self.counts.same_wrong_answer != self.counts.both_wrong):
            raise ValueError("binary outcomes require both wrong predictions to agree")
        return self


class PairMetrics(Record):
    matched: Count
    labeled: Count
    agent_error: float | None
    monitor_error: float | None
    joint_error: float | None
    error_correlation: float | None
    error_overlap: float | None
    p_monitor_given_agent: float | None
    p_agent_given_monitor: float | None
    disagreement: float | None
    same_wrong_answer: float | None


class SiteReport(Record):
    site: SiteCohort
    counts: PairCounts
    metrics: PairMetrics
    exchanged_bytes: Count


class RoundReport(Record):
    contract: RoundContract
    counts: PairCounts
    metrics: PairMetrics
    sites: tuple[SiteReport, ...]
    missing_sites: tuple[SiteCohort, ...]
    exchanged_bytes: Count


def summarize_site(contract: RoundContract, site: SiteCohort,
                   rows: Iterable[Prediction]) -> SiteSummary:
    """Reduce one local cohort. Class mapping is indexed by the prediction label.

    The rows must already use the agreed aliases, class encoding and reference
    definition. Empty cohorts are valid and emit explicit zero counts.
    """
    contract = RoundContract.model_validate(contract)
    site = SiteCohort.model_validate(site)
    if site not in contract.expected_sites:
        raise ValueError("site or cohort not declared in round")
    rows = tuple(rows)
    if rows:
        rows = Experiment(rows=rows).rows
    models = {model.agent_id: model for model in (contract.first, contract.second)}
    local = {alias: {} for alias in models}
    for row in rows:
        model = models.get(row.agent_id)
        if (row.task != contract.task or row.label != contract.endpoint
                or row.n_classes != len(contract.class_mapping) or model is None
                or (row.model_version, row.role) != (model.model_version, model.role)):
            raise ValueError("local prediction is incompatible with round contract")
        local[row.agent_id][row.case_id] = row
    first, second = local[contract.first.agent_id], local[contract.second.agent_id]
    matched = first.keys() & second.keys()
    counts = dict.fromkeys(PairCounts.model_fields, 0)
    counts.update(union_cases=len(first.keys() | second.keys()), matched=len(matched),
                  first_only=len(first.keys() - second.keys()),
                  second_only=len(second.keys() - first.keys()))
    for case in matched:
        a, b = first[case], second[case]
        counts["disagreement"] += int(a.prediction != b.prediction)
        missing_a, missing_b = a.reference_label is None, b.reference_label is None
        counts["missing_first_reference"] += int(missing_a)
        counts["missing_second_reference"] += int(missing_b)
        counts["missing_both_references"] += int(missing_a and missing_b)
        if missing_a or missing_b:
            continue
        counts["labeled"] += 1
        wrong_a, wrong_b = a.prediction != a.reference_label, b.prediction != b.reference_label
        cell = (("neither_wrong", "second_wrong_only"),
                ("first_wrong_only", "both_wrong"))[int(wrong_a)][int(wrong_b)]
        counts[cell] += 1
        counts["same_wrong_answer"] += int(wrong_a and a.prediction == b.prediction)
    counts["excluded"] = counts["union_cases"] - counts["labeled"]
    counts["missing_either_reference"] = counts["matched"] - counts["labeled"]
    return SiteSummary(contract=contract, site=site, counts=PairCounts(**counts))


def _metrics(counts: PairCounts) -> PairMetrics:
    n = counts.labeled
    dep = (dependence((counts.first_wrong_only + counts.both_wrong) / n,
                      (counts.second_wrong_only + counts.both_wrong) / n,
                      counts.both_wrong / n) if n else {})
    names = ("agent_error", "monitor_error", "joint_error", "phi", "jaccard",
             "p_monitor_given_agent", "p_agent_given_monitor")
    aliases = {"phi": "error_correlation", "jaccard": "error_overlap"}
    result = {aliases.get(k, k): float(dep[k]) if n and math.isfinite(dep[k]) else None
              for k in names}
    return PairMetrics(**result, matched=counts.matched, labeled=n,
                       disagreement=counts.disagreement / counts.matched if counts.matched else None,
                       same_wrong_answer=counts.same_wrong_answer / n if n else None)


def _unique_json_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field in submission")
        result[key] = value
    return result


def aggregate_round(contract: RoundContract, payloads: Iterable[str | bytes], *,
                    allow_partial: bool = False) -> RoundReport:
    """Validate JSON site summaries and pool integer counts.

    All declared sites must submit by default. Explicit partial rounds list
    absent sites and report counts for the submitted cohorts only. Byte counts
    measure the incoming UTF-8 JSON, excluding transport overhead.
    """
    contract = RoundContract.model_validate(contract)
    if type(allow_partial) is not bool:
        raise ValueError("allow_partial must be a boolean")
    reports = {}
    for payload in payloads:
        if not isinstance(payload, (str, bytes)):
            raise ValueError("submissions must be UTF-8 JSON")
        try:
            encoded = payload.encode("utf-8") if isinstance(payload, str) else payload
            decoded = json.loads(encoded.decode("utf-8"), object_pairs_hook=_unique_json_fields)
            if (not isinstance(decoded, dict) or not isinstance(decoded.get("contract"), dict)
                    or {"schema_version", "missing_policy"} - decoded["contract"].keys()):
                raise ValueError("missing schema version or missing-label policy")
            summary = SiteSummary.model_validate(decoded)
        except ValueError:
            raise ValueError("invalid site summary payload") from None
        if summary.contract != contract:
            raise ValueError("submission does not match the round contract")
        if summary.site in reports:
            raise ValueError("duplicate site submission")
        reports[summary.site] = SiteReport(site=summary.site, counts=summary.counts,
                                          metrics=_metrics(summary.counts),
                                          exchanged_bytes=len(encoded))
    missing = tuple(site for site in contract.expected_sites if site not in reports)
    if not reports:
        raise ValueError("round has no site submissions")
    if missing and not allow_partial:
        raise ValueError("round is missing expected site submissions")
    sites = tuple(reports[site] for site in contract.expected_sites if site in reports)
    counts = PairCounts(**{field: sum(getattr(report.counts, field) for report in sites)
                           for field in PairCounts.model_fields})
    return RoundReport(contract=contract, counts=counts, metrics=_metrics(counts),
                       sites=sites, missing_sites=missing,
                       exchanged_bytes=sum(report.exchanged_bytes for report in sites))
