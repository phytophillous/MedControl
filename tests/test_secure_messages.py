import base64
import json

import pytest

pytest.importorskip("cryptography")

from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem

from medcontrol.core.schemas import Model, Prediction
from medcontrol.federated import RoundContract, SiteCohort, summarize_site
from medcontrol.integrity import ReplayLedger, TrustedKeyRegistry, sign_manifest
from medcontrol.secure_messages import (EncryptedEnvelope, PURPOSE, _artifacts,
                                         open_site_summary, seal_site_summary)


@pytest.fixture
def exchange(tmp_path):
    site = SiteCohort(site_id="site-a", cohort_id="synthetic-a")
    models = (Model(agent_id="a", model_version="1"),
              Model(agent_id="b", model_version="1", role="monitor"))
    contract = RoundContract(round_id="round-a", task="toy", endpoint="target",
                             first=models[0], second=models[1], class_mapping=("no", "yes"),
                             reference_definition="synthetic", expected_sites=(site,))
    rows = [Prediction(**model.model_dump(), case_id="local-only", task="toy",
                       prediction=i, reference_label=0) for i, model in enumerate(models)]
    summary = summarize_site(contract, site, rows)
    signing = mldsa.MLDSA65PrivateKey.generate()
    receiver = mlkem.MLKEM768PrivateKey.generate()
    registry = TrustedKeyRegistry()
    registry.register(site.site_id, signing.public_key())
    path = tmp_path / "replay.sqlite"
    expected = dict(contract=contract, site=site, recipient="coordinator",
                    receiver_key=receiver, registry=registry, ledger=ReplayLedger(path))
    return summary, signing, receiver, expected, path


def seal(summary, signing, receiver):
    return seal_site_summary(summary, recipient="coordinator",
                             receiver_key=receiver.public_key(), signing_key=signing)


def test_authenticated_ciphertext_and_durable_replay(exchange):
    summary, signing, receiver, expected, path = exchange
    wire = seal(summary, signing, receiver)
    fresh = seal(summary, signing, receiver)
    assert wire != fresh
    assert b"local-only" not in wire and b"both_wrong" not in wire
    assert open_site_summary(wire, **expected) == summary
    expected["ledger"] = ReplayLedger(path)
    with pytest.raises(ValueError, match="replay"):
        open_site_summary(fresh, **expected)
    rotated = mldsa.MLDSA65PrivateKey.generate()
    expected["registry"].rotate(summary.site.site_id, rotated.public_key())
    with pytest.raises(ValueError, match="replay"):
        open_site_summary(seal(summary, rotated, receiver), **expected)


def test_tampering_wrong_recipient_and_invalid_first(exchange):
    summary, signing, receiver, expected, _ = exchange
    wire = seal(summary, signing, receiver)
    item = EncryptedEnvelope.model_validate_json(wire)
    raw = bytearray(base64.b64decode(item.ciphertext))
    raw[-1] ^= 1
    modified = item.model_copy(update={"ciphertext": base64.b64encode(raw).decode()})
    with pytest.raises(ValueError):
        open_site_summary(modified.model_dump_json().encode(), **expected)
    with pytest.raises(ValueError):
        open_site_summary(wire, **(expected | {"receiver_key": mlkem.MLKEM768PrivateKey.generate()}))
    with pytest.raises(ValueError):
        open_site_summary(wire, **(expected | {"recipient": "other"}))
    # Even validly signed invalid ciphertext must not consume the slot.
    invalid = b"invalid ciphertext"
    invalid_signed = sign_manifest(
        signing, round_id=summary.contract.round_id, sender=summary.site.site_id,
        recipient="coordinator", purpose=PURPOSE, message_id=item.signed.manifest.message_id,
        artifacts=_artifacts(summary.contract, receiver.public_key().public_bytes_raw(), invalid),
    )
    forged = EncryptedEnvelope(signed=invalid_signed, ciphertext=base64.b64encode(invalid).decode())
    with pytest.raises(ValueError, match="invalid encrypted summary"):
        open_site_summary(forged.model_dump_json().encode(), **expected)
    assert open_site_summary(wire, **expected) == summary


def test_malformed_and_contract_mismatch(exchange):
    summary, signing, receiver, expected, _ = exchange
    wire = seal(summary, signing, receiver)
    data = json.loads(wire)
    repeated = b'{"ciphertext":"bad",' + wire[1:]
    with pytest.raises(ValueError, match="invalid encrypted envelope"):
        open_site_summary(repeated, **expected)
    with pytest.raises(ValueError, match="invalid encrypted envelope"):
        open_site_summary(b"[" * 2000 + b"]" * 2000, **expected)
    data["ciphertext"] = "!"
    with pytest.raises(ValueError, match="invalid encrypted envelope"):
        open_site_summary(json.dumps(data).encode(), **expected)
    wrong_contract = summary.contract.model_copy(update={"reference_definition": "other"})
    with pytest.raises(ValueError):
        open_site_summary(wire, **(expected | {"contract": wrong_contract}))
    assert open_site_summary(wire, **expected) == summary


def test_spawned_receiver(tmp_path):
    from examples.pqc_exchange import demonstrate
    result = demonstrate(tmp_path / "transport.sqlite")
    assert result["accepted"] is True
    assert result["labeled"] == 1
    assert result["wire_bytes"] > 1088
