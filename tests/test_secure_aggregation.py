import pytest

from medcontrol.core.schemas import Model, Prediction
from medcontrol.federated import RoundContract, SiteCohort, aggregate_round, summarize_site
from medcontrol.secure_aggregation import PLAIN_MODULUS, secure_round

pytest.importorskip("tenseal")


@pytest.fixture
def panel():
    sites = tuple(SiteCohort(site_id=f"site-{i}", cohort_id=f"cohort-{i}") for i in range(3))
    models = (Model(agent_id="a", model_version="1"),
              Model(agent_id="b", model_version="1", role="monitor"))
    contract = RoundContract(round_id="secure-demo", task="toy", endpoint="target",
                             first=models[0], second=models[1], class_mapping=("no", "yes"),
                             reference_definition="synthetic", expected_sites=sites)
    panels = [
        [(1, 0, 0), (0, 0, 0)],
        [(0, 1, 0), (None, 1, 0), (0, 0, 1)],
        [(1, 1, 1), (1, 0, 0), (0, 0, None), (0, 1, 1)],
    ]
    cohorts = []
    for site, cases in zip(sites, panels):
        rows = [Prediction(**model.model_dump(), case_id=f"local-{i}", task="toy",
                           reference_label=ref, prediction=pred)
                for i, (ref, first, second) in enumerate(cases)
                for model, pred in zip(models, (first, second)) if pred is not None]
        cohorts.append((site, rows))
    return contract, cohorts


def test_encrypted_round_matches_plaintext(panel):
    contract, cohorts = panel
    expected = aggregate_round(contract, [
        summarize_site(contract, site, rows).model_dump_json() for site, rows in cohorts
    ])
    result = secure_round(contract, cohorts)
    assert result.counts == expected.counts
    assert result.metrics == expected.metrics
    assert result.participants == 3
    assert result.site_ciphertext_bytes > result.aggregate_ciphertext_bytes > 0
    assert result.public_context_bytes > 0
    payload = result.model_dump_json()
    assert "local-" not in payload and "case_id" not in payload
    assert "sites" not in type(result).model_fields


def test_missing_duplicate_and_bound(panel):
    contract, cohorts = panel
    with pytest.raises(ValueError, match="participate"):
        secure_round(contract, cohorts[:2])
    with pytest.raises(ValueError, match="duplicate"):
        secure_round(contract, [*cohorts[:2], cohorts[0]])
    with pytest.raises(ValueError, match="plaintext range"):
        secure_round(contract, cohorts, max_local_cases=PLAIN_MODULUS)
    with pytest.raises(ValueError, match="nonempty"):
        secure_round(contract, [*cohorts[:2], (cohorts[2][0], [])])
    for invalid in (True, "1", float("inf")):
        with pytest.raises(ValueError, match="timeout"):
            secure_round(contract, cohorts, timeout=invalid)


def test_dropout_aborts(panel):
    contract, cohorts = panel
    with pytest.raises(TimeoutError):
        secure_round(contract, cohorts, timeout=0.001)
    with pytest.raises(RuntimeError, match="worker failed"):
        secure_round(contract, cohorts, max_local_cases=2)


def test_zero_labeled_round(panel):
    contract, cohorts = panel
    cohorts = [(site, [row.model_copy(update={"reference_label": None}) for row in rows])
               for site, rows in cohorts]
    # Mapping inputs accepted by preflight validation must be normalized before dispatch.
    result = secure_round(contract, [(site.model_dump(), rows) for site, rows in cohorts],
                          max_local_cases=4)
    assert result.counts.labeled == 0
    assert result.metrics.joint_error is None
    assert result.metrics.error_correlation is None
    assert result.metrics.disagreement is not None
