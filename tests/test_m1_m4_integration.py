"""Synthetic integration across the four research subsystems."""
import pytest

from medcontrol.core.schemas import Model, Prediction
from medcontrol.data_protection import AccessGrant, ResearchStore, Role
from medcontrol.federated import RoundContract, SiteCohort, aggregate_round, summarize_site


def test_synthetic_site_integrity_aggregation_and_private_release(tmp_path):
    pytest.importorskip("cryptography")
    pytest.importorskip("tenseal")
    pytest.importorskip("opendp")
    from cryptography.hazmat.primitives.asymmetric import mlkem, mldsa
    from medcontrol.differential_privacy import PatientPair, PrivacyLedger, _patient_counts
    from medcontrol.integrity import ReplayLedger, TrustedKeyRegistry
    from medcontrol.secure_aggregation import secure_round
    from medcontrol.secure_messages import open_site_summary, seal_site_summary

    sites = tuple(SiteCohort(site_id=f"site-{i}", cohort_id=f"cohort-{i}") for i in range(3))
    models = (Model(agent_id="draft", model_version="v1"),
              Model(agent_id="monitor", model_version="v2", role="monitor"))
    contract = RoundContract(
        round_id="integration-round", task="toy", endpoint="target",
        first=models[0], second=models[1], class_mapping=("negative", "positive"),
        reference_definition="synthetic", expected_sites=sites,
    )
    panels = [
        [(0, 0, 0), (1, 0, 0)],
        [(0, 1, 0), (None, 1, 0), (0, 0, 1)],
        [(1, 1, 1), (1, 0, 0), (0, 0, None), (0, 1, 1)],
    ]
    grants = {f"token-{i}": AccessGrant(site_id=site.site_id, role=Role.ANALYST)
              for i, site in enumerate(sites)}
    store = ResearchStore(grants, artifact_retention=60, audit_retention=60)
    receiver = mlkem.MLKEM768PrivateKey.generate()
    trust = TrustedKeyRegistry()
    replay = ReplayLedger(tmp_path / "replay.sqlite")
    verified, local_cohorts, bounded_patients = [], [], []

    for i, (site, panel) in enumerate(zip(sites, panels)):
        rows = []
        for j, (reference, first, second) in enumerate(panel):
            for model, prediction in zip(models, (first, second)):
                if prediction is not None:
                    rows.append(Prediction(
                        **model.model_dump(), case_id=f"LOCAL-{j}", task="toy",
                        prediction=prediction, reference_label=reference,
                        probability=.8, confidence=.9,
                    ))
            # The trusted synthetic curator can attest that these site-qualified
            # keys identify disjoint patients. Randomized local aliases are not
            # patient identifiers and must not be used for privacy accounting.
            bounded_patients.append(PatientPair(
                patient_id=f"LOCAL-{i}-{j}",
                first_wrong=first != reference if None not in (first, reference) else None,
                second_wrong=second != reference if None not in (second, reference) else None,
            ))
        local_cohorts.append((site, rows))
        token = f"token-{i}"
        artifact = store.create_summary(token, contract, site, rows)
        summary = store.read_summary(token, site.site_id, artifact)
        assert summary == summarize_site(contract, site, rows)
        with pytest.raises(PermissionError):
            store.read_summary(f"token-{(i+1)%3}", site.site_id, artifact)
        signer = mldsa.MLDSA65PrivateKey.generate()
        trust.register(site.site_id, signer.public_key())
        wire = seal_site_summary(summary, recipient="coordinator",
                                 receiver_key=receiver.public_key(), signing_key=signer)
        assert b"LOCAL-" not in wire and b"both_wrong" not in wire
        expected = dict(contract=contract, site=site, recipient="coordinator",
                        receiver_key=receiver, registry=trust, ledger=replay)
        accepted = open_site_summary(wire, **expected)
        assert accepted == summary
        with pytest.raises(ValueError, match="replay"):
            open_site_summary(wire, **expected)
        verified.append(accepted.model_dump_json())

    # These are separate synthetic experiment paths. Production private releases
    # must not expose the exact pooled result alongside a noisy publication.
    pooled = aggregate_round(contract, verified)
    encrypted = secure_round(contract, local_cohorts, max_local_cases=4)
    assert pooled.counts == encrypted.counts
    assert pooled.metrics == encrypted.metrics
    counts, _ = _patient_counts(bounded_patients)
    assert counts == (pooled.counts.neither_wrong, pooled.counts.second_wrong_only,
                      pooled.counts.first_wrong_only, pooled.counts.both_wrong)
    assert len(bounded_patients) == pooled.counts.union_cases == 9

    ledger_path = tmp_path / "privacy.sqlite"
    ledger = PrivacyLedger(ledger_path, scope_id="integration-public-scope", total_microepsilon=500000)
    release = ledger.release("integration-query", bounded_patients, microepsilon=500000)
    payload = release.model_dump_json()
    assert "LOCAL-" not in payload and "fingerprint" not in payload
    assert "union_cases" not in payload and "missing" not in payload
    assert release.metrics.n == sum(release.cells)
    reopened = PrivacyLedger(ledger_path, scope_id="integration-public-scope", total_microepsilon=500000)
    assert reopened.release("integration-query", reversed(bounded_patients),
                            microepsilon=500000) == release
    with pytest.raises(ValueError, match="exhausted"):
        reopened.release("another-query", bounded_patients, microepsilon=1)
