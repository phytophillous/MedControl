import json
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("cryptography")
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, x25519

from medcontrol.integrity import (
    ReplayLedger, SignedManifest, TrustedKeyRegistry, key_fingerprint,
    sign_manifest, verify_manifest,
)


def context(round_id="r-1"):
    return dict(round_id=round_id, sender="site-1", recipient="coordinator", purpose="summary")


def expected(round_id="r-1"):
    return {f"expected_{key}": value for key, value in context(round_id).items()}


ARTIFACTS = {"ciphertext": b"private-test-payload", "associated": b"other"}


@pytest.mark.parametrize("factory", [ed25519.Ed25519PrivateKey, mldsa.MLDSA65PrivateKey])
def test_sign_verify_and_bind_artifact_bundle(factory):
    key = factory.generate()
    registry = TrustedKeyRegistry()
    fingerprint = registry.register("site-1", key.public_key())
    signed = sign_manifest(key, **context(), message_id="m-1", artifacts=ARTIFACTS)
    assert signed.manifest.key_id == fingerprint == key_fingerprint(key.public_key())
    assert "private-test-payload" not in signed.model_dump_json()
    parsed = SignedManifest.model_validate_json(signed.model_dump_json())
    assert verify_manifest(parsed, registry, **expected(),
                           artifacts=dict(reversed(tuple(ARTIFACTS.items())))) == signed.manifest
    with pytest.raises(ValueError, match="digest"):
        verify_manifest(parsed, registry, **expected(),
                        artifacts={**ARTIFACTS, "ciphertext": b"altered"})
    with pytest.raises(ValueError, match="digest"):
        verify_manifest(parsed, registry, **expected(), artifacts={"ciphertext": ARTIFACTS["ciphertext"]})
    for field in expected():
        with pytest.raises(ValueError, match="context"):
            verify_manifest(parsed, registry, **{**expected(), field: "other"}, artifacts=ARTIFACTS)


def test_tampering_and_untrusted_keys():
    key = ed25519.Ed25519PrivateKey.generate()
    registry = TrustedKeyRegistry()
    registry.register("site-1", key.public_key())
    signed = sign_manifest(key, **context(), message_id="m-1", artifacts=ARTIFACTS)
    for field, value in [
        ("message_id", "tampered"),
        ("key_id", "0" * 64),
    ]:
        changed = signed.model_copy(update={"manifest": signed.manifest.model_copy(update={field: value})})
        with pytest.raises(ValueError):
            verify_manifest(changed, registry, **expected(), artifacts=ARTIFACTS)
    bad_signature = ("0" if signed.signature[0] != "0" else "1") + signed.signature[1:]
    with pytest.raises(ValueError, match="signature"):
        verify_manifest(signed.model_copy(update={"signature": bad_signature}), registry,
                        **expected(), artifacts=ARTIFACTS)
    unauthorized = sign_manifest(ed25519.Ed25519PrivateKey.generate(), **context(),
                                 message_id="m-2", artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="not trusted"):
        verify_manifest(unauthorized, registry, **expected(), artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="unsupported"):
        registry.rotate("site-1", x25519.X25519PrivateKey.generate().public_key())
    malformed = json.loads(signed.model_dump_json())
    malformed["manifest"]["schema_version"] = True
    with pytest.raises(ValueError):
        SignedManifest.model_validate(malformed)


def test_rotation_revocation_and_slot_replay(tmp_path):
    key = ed25519.Ed25519PrivateKey.generate()
    registry = TrustedKeyRegistry()
    registry.register("site-1", key.public_key())
    ledger = ReplayLedger(tmp_path / "replay.sqlite")
    signed = sign_manifest(key, **context(), message_id="m-1", artifacts=ARTIFACTS)
    # Verification alone never consumes the slot.
    verify_manifest(signed, registry, **expected(), artifacts=ARTIFACTS)
    ledger.verify_and_consume(signed, registry, **expected(), artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="replayed"):
        ReplayLedger(tmp_path / "replay.sqlite").verify_and_consume(
            signed, registry, **expected(), artifacts=ARTIFACTS)
    replacement = mldsa.MLDSA65PrivateKey.generate()
    registry.rotate("site-1", replacement.public_key())
    with pytest.raises(ValueError, match="not trusted"):
        verify_manifest(signed, registry, **expected(), artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="fresh"):
        registry.rotate("site-1", key.public_key())
    fresh_id = sign_manifest(replacement, **context(), message_id="new", artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="round slot"):
        ledger.verify_and_consume(fresh_id, registry, **expected(), artifacts=ARTIFACTS)
    new_round = sign_manifest(replacement, **context("r-2"), message_id="m-2", artifacts=ARTIFACTS)
    ledger.verify_and_consume(new_round, registry, **expected("r-2"), artifacts=ARTIFACTS)
    registry.revoke("site-1")
    with pytest.raises(ValueError, match="not trusted"):
        verify_manifest(new_round, registry, **expected("r-2"), artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="already provisioned"):
        registry.register("site-1", replacement.public_key())


def test_failed_verification_never_consumes_and_parallel_claim(tmp_path):
    key = ed25519.Ed25519PrivateKey.generate()
    registry = TrustedKeyRegistry()
    registry.register("site-1", key.public_key())
    path = tmp_path / "replay.sqlite"
    ledger = ReplayLedger(path)
    signed = sign_manifest(key, **context(), message_id="m-1", artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="digest"):
        ledger.verify_and_consume(signed, registry, **expected(), artifacts={"x": b"bad"})
    # Independent verifier instances use separate locks and connections to the same file.
    def claim(i):
        local = ReplayLedger(path)
        local_registry = TrustedKeyRegistry()
        local_registry.register("site-1", key.public_key())
        message = sign_manifest(key, **context(), message_id=f"m-{i}", artifacts=ARTIFACTS)
        return local.verify_and_consume(message, local_registry, **expected(), artifacts=ARTIFACTS)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(claim, i) for i in range(2)]
        successes = [f.result() for f in futures if f.exception() is None]
        failures = [f.exception() for f in futures if f.exception() is not None]
    assert len(successes) == len(failures) == 1
    assert "replayed" in str(failures[0])
    # Message ID reuse in another logical slot is rejected.
    reused = sign_manifest(key, **context("r-2"), message_id=successes[0].message_id, artifacts=ARTIFACTS)
    with pytest.raises(ValueError, match="replayed"):
        ledger.verify_and_consume(reused, registry, **expected("r-2"), artifacts=ARTIFACTS)
