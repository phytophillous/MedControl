"""Signed single-message HPKE transport for synthetic site summaries."""
import base64
import hashlib
import json

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem

from .core.schemas import Name, Record
from .crypto import _payload
from .federated import RoundContract, SiteCohort, SiteSummary, _unique_json_fields
from .integrity import (ReplayLedger, SignedManifest, TrustedKeyRegistry,
                        key_fingerprint, sign_manifest, verify_manifest)

PURPOSE = "site-summary-hpke-v1"
MAX_PLAINTEXT = 1_000_000
MAX_WIRE = 2_000_000


class EncryptedEnvelope(Record):
    signed: SignedManifest
    ciphertext: str


def _suite():
    return hpke.Suite(hpke.KEM.MLKEM768, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _contract_bytes(contract: RoundContract) -> bytes:
    return _payload(contract.model_dump(mode="json"))


def _message_id(contract: RoundContract, site: SiteCohort, recipient: str) -> str:
    # One accepted message per logical slot, independent of key epochs or encryption randomness.
    return hashlib.sha256(_payload({
        "round_id": contract.round_id, "sender": site.site_id,
        "recipient": recipient, "purpose": PURPOSE,
    })).hexdigest()


def _info(contract: RoundContract, site: SiteCohort, recipient: str, signing_key_id: str,
          receiver_public: bytes) -> bytes:
    return _payload({
        "protocol": PURPOSE, "suite": "ML-KEM-768/HKDF-SHA256/AES-256-GCM",
        "round": contract.round_id, "site": site.site_id, "cohort": site.cohort_id,
        "recipient": recipient, "signing_key_id": signing_key_id,
        "receiver_key_id": hashlib.sha256(receiver_public).hexdigest(),
        "contract_digest": hashlib.sha256(_contract_bytes(contract)).hexdigest(),
        "message_id": _message_id(contract, site, recipient),
    })


def _artifacts(contract, receiver_public, ciphertext):
    return {"contract": _contract_bytes(contract),
            "receiver_key": receiver_public, "ciphertext": ciphertext}


def seal_site_summary(summary: SiteSummary, *, recipient: Name,
                      receiver_key: mlkem.MLKEM768PublicKey, signing_key) -> bytes:
    """Encrypt a summary to an independently provisioned receiver public key."""
    summary = SiteSummary.model_validate(summary)
    if not isinstance(receiver_key, mlkem.MLKEM768PublicKey):
        raise ValueError("receiver must have an ML-KEM-768 public key")
    receiver_public = receiver_key.public_bytes_raw()
    plaintext = summary.model_dump_json().encode("utf-8")
    if len(plaintext) > MAX_PLAINTEXT:
        raise ValueError("summary exceeds message limit")
    contract, site = summary.contract, summary.site
    info = _info(contract, site, recipient, key_fingerprint(signing_key.public_key()), receiver_public)
    ciphertext = _suite().encrypt(plaintext, receiver_key, info=info)
    signed = sign_manifest(
        signing_key, round_id=contract.round_id, sender=site.site_id,
        recipient=recipient, purpose=PURPOSE, message_id=_message_id(contract, site, recipient),
        artifacts=_artifacts(contract, receiver_public, ciphertext),
    )
    envelope = EncryptedEnvelope(signed=signed, ciphertext=base64.b64encode(ciphertext).decode("ascii"))
    wire = envelope.model_dump_json().encode("utf-8")
    if len(wire) > MAX_WIRE:
        raise ValueError("encrypted message exceeds limit")
    return wire


def open_site_summary(wire: bytes, *, contract: RoundContract, site: SiteCohort,
                      recipient: Name, receiver_key: mlkem.MLKEM768PrivateKey,
                      registry: TrustedKeyRegistry, ledger: ReplayLedger) -> SiteSummary:
    """Verify before decrypting and consume the verified slot before returning it."""
    contract = RoundContract.model_validate(contract)
    site = SiteCohort.model_validate(site)
    if site not in contract.expected_sites:
        raise ValueError("site not declared in round")
    if not isinstance(receiver_key, mlkem.MLKEM768PrivateKey):
        raise ValueError("receiver must have an ML-KEM-768 private key")
    if not isinstance(wire, bytes) or len(wire) > MAX_WIRE:
        raise ValueError("invalid encrypted message size")
    try:
        envelope = EncryptedEnvelope.model_validate(
            json.loads(wire.decode("utf-8"), object_pairs_hook=_unique_json_fields))
        ciphertext = base64.b64decode(envelope.ciphertext, validate=True)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("invalid encrypted envelope") from None
    signed = envelope.signed
    if signed.manifest.message_id != _message_id(contract, site, recipient):
        raise ValueError("unexpected message identifier")
    receiver_public = receiver_key.public_key().public_bytes_raw()
    expected = dict(expected_round_id=contract.round_id, expected_sender=site.site_id,
                    expected_recipient=recipient, expected_purpose=PURPOSE,
                    artifacts=_artifacts(contract, receiver_public, ciphertext))
    verify_manifest(signed, registry, **expected)
    info = _info(contract, site, recipient, signed.manifest.key_id, receiver_public)
    try:
        plaintext = _suite().decrypt(ciphertext, receiver_key, info=info)
        if len(plaintext) > MAX_PLAINTEXT:
            raise ValueError("summary exceeds message limit")
        decoded = json.loads(plaintext.decode("utf-8"), object_pairs_hook=_unique_json_fields)
        if (not isinstance(decoded, dict) or not isinstance(decoded.get("contract"), dict)
                or {"schema_version", "missing_policy"} - decoded["contract"].keys()):
            raise ValueError("missing contract fields")
        summary = SiteSummary.model_validate(decoded)
    except Exception:
        raise ValueError("invalid encrypted summary") from None
    if summary.contract != contract or summary.site != site:
        raise ValueError("summary does not match expected round and site")
    ledger.verify_and_consume(signed, registry, **expected)
    return summary
