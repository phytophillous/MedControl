import json

import pytest
from pydantic import ValidationError

from medcontrol.core.schemas import Model, Prediction
from medcontrol.federated import RoundContract, SiteCohort, aggregate_round, summarize_site
from medcontrol.sdk import MedControl


@pytest.fixture
def contract():
    return RoundContract(
        round_id="synthetic-round-1", task="classification", endpoint="target",
        first=Model(agent_id="a", model_version="v1"),
        second=Model(agent_id="b", model_version="v2"),
        class_mapping=("negative", "positive", "indeterminate"),
        reference_definition="synthetic truth v1",
        expected_sites=tuple(SiteCohort(site_id=f"site-{i}", cohort_id=f"cohort-{i}")
                             for i in range(3)),
    )


def make_rows(contract, cases):
    rows = []
    for i, pair in enumerate(cases):
        for model, outcome in zip((contract.first, contract.second), pair):
            if outcome is not None:
                prediction, reference = outcome
                rows.append(Prediction(
                    case_id=f"LOCAL-CASE-{i}", task=contract.task, label=contract.endpoint,
                    n_classes=len(contract.class_mapping), agent_id=model.agent_id,
                    model_version=model.model_version, role=model.role,
                    prediction=prediction, reference_label=reference,
                ))
    return rows


@pytest.fixture
def sites(contract):
    return [
        make_rows(contract, [((0, 0), (0, 0)), ((1, 1), (1, 1))]),
        make_rows(contract, [
            ((0, 0), (1, 0)),
            ((1, 0), (0, 0)),
            ((1, 0), (1, 0)),
            ((1, 0), (2, 0)),
            ((0, 0), (0, None)),
        ]),
        make_rows(contract, [
            ((1, 1), (2, 1)),
            ((1, 1), (1, 1)),
            ((1, 0), (2, 0)),
            ((0, None), (1, 0)),
            ((1, None), (1, None)),
            ((1, 1), None),
            (None, (1, 1)),
        ]),
    ]


def serialized(contract, sites):
    return [summarize_site(contract, site, rows).model_dump_json()
            for site, rows in zip(contract.expected_sites, sites)]


def test_three_unequal_sites_match_pooled_sdk(contract, sites):
    payloads = serialized(contract, sites)
    report = aggregate_round(contract, [payloads[2].encode("utf-8"), *payloads[:2]])
    # Local identifiers may collide across disjoint sites. The pooled baseline
    # qualifies each local identifier with its site before passing rows to the SDK.
    pooled = [row.model_copy(update={"case_id": f"{site.site_id}-{row.case_id}"})
              for site, rows in zip(contract.expected_sites, sites) for row in rows]
    sdk = MedControl()
    endpoint = sdk.evaluate(sdk.load_data(pooled)).endpoints["target"]
    central = endpoint["pairs"][0]
    assert endpoint["pattern_order"] == ["a", "b"]
    assert endpoint["patterns"] == {
        "00": report.counts.neither_wrong, "01": report.counts.second_wrong_only,
        "10": report.counts.first_wrong_only, "11": report.counts.both_wrong,
    }
    for key, value in report.metrics.model_dump().items():
        if isinstance(value, float):
            assert value == pytest.approx(central[key])
        else:
            assert value == central[key]
    assert report.counts.model_dump() == dict(
        union_cases=14, matched=12, labeled=9, excluded=5, first_only=1, second_only=1,
        missing_first_reference=2, missing_second_reference=2,
        missing_both_references=1, missing_either_reference=3,
        neither_wrong=3, second_wrong_only=2, first_wrong_only=1, both_wrong=3,
        disagreement=6, same_wrong_answer=1,
    )
    assert [r.counts.union_cases for r in report.sites] == [2, 5, 7]
    assert report.sites[0].metrics.error_correlation is None
    assert report.sites[0].metrics.error_overlap is None
    assert report.exchanged_bytes == sum(len(p.encode("utf-8")) for p in payloads)
    assert sum(r.exchanged_bytes for r in report.sites) == report.exchanged_bytes
    assert not report.missing_sites
    assert all("LOCAL-CASE" not in p and "case_id" not in p for p in payloads)
    assert "LOCAL-CASE" not in report.model_dump_json()


def test_zero_support_is_distinct_from_absent(contract):
    payloads = serialized(contract, [
        make_rows(contract, [((1, None), (0, None))]),
        [],
        make_rows(contract, [((1, 0), (1, 0))]),
    ])
    report = aggregate_round(contract, payloads)
    first, second, third = report.sites
    assert first.counts.matched == 1
    assert first.counts.labeled == 0
    assert first.metrics.disagreement == 1
    assert first.metrics.joint_error is None
    assert second.counts.union_cases == 0
    assert second.metrics.disagreement is None
    assert third.metrics.joint_error == 1
    assert third.metrics.error_correlation is None
    assert third.metrics.error_overlap == 1
    with pytest.raises(ValueError, match="missing"):
        aggregate_round(contract, payloads[:1])
    partial = aggregate_round(contract, payloads[:1], allow_partial=True)
    assert partial.missing_sites == contract.expected_sites[1:]
    assert partial.counts.excluded == 1 and partial.metrics.joint_error is None
    with pytest.raises(ValueError, match="boolean"):
        aggregate_round(contract, payloads[:1], allow_partial="true")
    with pytest.raises(ValueError, match="no site"):
        aggregate_round(contract, [], allow_partial=True)


@pytest.mark.parametrize("reference", [0, None])
def test_pooled_constant_and_unlabeled_match_sdk(contract, reference):
    sites = [make_rows(contract, [((1, reference), (1, reference))] * n)
             for n in (1, 2, 3)]
    report = aggregate_round(contract, serialized(contract, sites))
    pooled = [row.model_copy(update={"case_id": f"{site.site_id}-{row.case_id}"})
              for site, rows in zip(contract.expected_sites, sites) for row in rows]
    sdk = MedControl()
    central = sdk.evaluate(sdk.load_data(pooled)).endpoints["target"]["pairs"][0]
    for key, value in report.metrics.model_dump().items():
        assert value == central[key]


def test_duplicate_undeclared_and_mismatched_rounds(contract, sites):
    payloads = serialized(contract, sites)
    with pytest.raises(ValueError, match="duplicate"):
        aggregate_round(contract, [*payloads, payloads[0]])
    for field, value in [
        ("round_id", "other"),
        ("class_mapping", ("positive", "negative", "indeterminate")),
        ("first", Model(agent_id="a", model_version="other").model_dump()),
        ("reference_definition", "other"),
    ]:
        other = json.loads(payloads[0])
        other["contract"][field] = value
        with pytest.raises(ValueError, match="round contract"):
            aggregate_round(contract, [json.dumps(other), *payloads[1:]])
    wrong_site = json.loads(payloads[0])
    wrong_site["site"]["cohort_id"] = "other"
    with pytest.raises(ValueError, match="invalid site"):
        aggregate_round(contract, [json.dumps(wrong_site), *payloads[1:]])
    with pytest.raises(ValidationError, match="unique"):
        RoundContract.model_validate(dict(contract.model_dump(), expected_sites=[
            SiteCohort(site_id="x", cohort_id="c"), SiteCohort(site_id="y", cohort_id="c")
        ]))
    with pytest.raises(ValidationError, match="unique"):
        RoundContract.model_validate(dict(contract.model_dump(), expected_sites=[
            SiteCohort(site_id="x", cohort_id="c"), SiteCohort(site_id="x", cohort_id="d")
        ]))


def test_malformed_site_payloads(contract, sites):
    payload = serialized(contract, sites)[0]
    for field, value in [
        ("both_wrong", -1), ("matched", True), ("union_cases", 2.0),
        ("labeled", 1), ("disagreement", 3), ("same_wrong_answer", 3),
        ("excluded", 2), ("unexpected_field", 1),
    ]:
        malformed = json.loads(payload)
        malformed["counts"][field] = value
        with pytest.raises(ValueError, match="invalid site"):
            aggregate_round(contract, [json.dumps(malformed)], allow_partial=True)
    for malformed in ("{", "[]", b"\xff", payload.replace('"matched":2', '"matched":2,"matched":2'),
                      payload.replace('"schema_version":1,', ""),
                      payload.replace('"schema_version":1', '"schema_version":true'),
                      payload.replace('"missing_policy":"both_present_and_labeled",', "")):
        with pytest.raises(ValueError, match="invalid site"):
            aggregate_round(contract, [malformed], allow_partial=True)
    with pytest.raises(ValueError, match="invalid site"):
        aggregate_round(contract, ["[" * 2000 + "]" * 2000], allow_partial=True)


def test_directional_metrics_follow_contract_order(contract, sites):
    forward = aggregate_round(contract, serialized(contract, sites))
    reversed_contract = contract.model_copy(update={"first": contract.second, "second": contract.first})
    reverse = aggregate_round(reversed_contract, serialized(reversed_contract, sites))
    assert reverse.counts.first_wrong_only == forward.counts.second_wrong_only
    assert reverse.counts.second_wrong_only == forward.counts.first_wrong_only
    assert reverse.metrics.agent_error == forward.metrics.monitor_error
    assert reverse.metrics.monitor_error == forward.metrics.agent_error
    assert reverse.metrics.p_monitor_given_agent == forward.metrics.p_agent_given_monitor
    assert reverse.metrics.p_agent_given_monitor == forward.metrics.p_monitor_given_agent
    assert reverse.metrics.error_correlation == forward.metrics.error_correlation
    assert reverse.metrics.error_overlap == forward.metrics.error_overlap


def test_large_imbalanced_counts_remain_defined(contract):
    from medcontrol.federated import PairCounts, SiteSummary
    n = 10**18
    values = dict.fromkeys(PairCounts.model_fields, 0)
    values.update(union_cases=n, matched=n, labeled=n, neither_wrong=1,
                  both_wrong=n-1, same_wrong_answer=n-1)
    summary = SiteSummary(contract=contract, site=contract.expected_sites[0],
                          counts=PairCounts(**values))
    report = aggregate_round(contract, [summary.model_dump_json()], allow_partial=True)
    assert report.metrics.error_correlation == 1
    assert report.metrics.error_overlap == 1


def test_local_input_is_validated(contract, sites):
    site = contract.expected_sites[0]
    rows = sites[0]
    for change in ({"model_version": "other"}, {"task": "other"}, {"label": "other"},
                   {"agent_id": "extra"}, {"n_classes": 2}):
        with pytest.raises(ValueError):
            summarize_site(contract, site, [rows[0].model_copy(update=change), *rows[1:]])
    with pytest.raises(ValueError):
        summarize_site(contract, site, [*rows, rows[0]])
    with pytest.raises(ValueError, match="conflicting references"):
        summarize_site(contract, site, [rows[0].model_copy(update={"reference_label": 1}),
                                        *rows[1:]])


def test_binary_same_wrong_agreement_is_required(contract):
    binary = RoundContract.model_validate(dict(contract.model_dump(), class_mapping=("0", "1")))
    rows = make_rows(binary, [((1, 0), (1, 0))])
    payload = summarize_site(binary, binary.expected_sites[0], rows).model_dump()
    payload["counts"]["same_wrong_answer"] = 0
    payload["counts"]["disagreement"] = 1
    with pytest.raises(ValueError, match="invalid site"):
        aggregate_round(binary, [json.dumps(payload)], allow_partial=True)

def test_byte_count_is_utf8_payload_length(contract):
    contract = RoundContract.model_validate(dict(contract.model_dump(), round_id="résumé"))
    payload = summarize_site(contract, contract.expected_sites[0], []).model_dump_json()
    assert len(payload.encode("utf-8")) > len(payload)
    report = aggregate_round(contract, [payload], allow_partial=True)
    assert report.exchanged_bytes == len(payload.encode("utf-8"))
