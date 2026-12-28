"""Signed round manifests and local replay protection.

Public keys are provisioned separately from messages. The caller must restore
current trust configuration after restart and retain the verifier's replay
database. One artifact bundle may be accepted per sender/recipient/round/purpose
slot, with globally unique message IDs per sender. This module is local.
"""
import hashlib
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from threading import RLock
from typing import Annotated, Literal, Self

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa
from pydantic import Field, field_validator, model_validator

from . import crypto
from .core.schemas import Name, Record


Algorithm = Literal["Ed25519", "ML-DSA-65"]
Digest = Annotated[str, Field(strict=True, min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
Signature = Annotated[str, Field(strict=True, min_length=128, max_length=6618, pattern=r"^[0-9a-f]+$")]
PublicKey = ed25519.Ed25519PublicKey | mldsa.MLDSA65PublicKey
PrivateKey = ed25519.Ed25519PrivateKey | mldsa.MLDSA65PrivateKey


class ArtifactDigest(Record):
    name: Name
    sha256: Digest


class RoundManifest(Record):
    schema_version: Literal[1]
    round_id: Name
    sender: Name
    recipient: Name
    purpose: Name
    message_id: Name
    key_id: Digest
    algorithm: Algorithm
    artifacts: tuple[ArtifactDigest, ...] = Field(min_length=1)

    @field_validator("schema_version", mode="before")
    @classmethod
    def version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema version must be an integer")
        return value

    @model_validator(mode="after")
    def ordered_artifacts(self) -> Self:
        names = [artifact.name for artifact in self.artifacts]
        if names != sorted(set(names)):
            raise ValueError("artifact names must be distinct and sorted")
        return self


class SignedManifest(Record):
    manifest: RoundManifest
    signature: Signature

    @model_validator(mode="after")
    def signature_size(self) -> Self:
        length = 128 if self.manifest.algorithm == "Ed25519" else 6618
        if len(self.signature) != length:
            raise ValueError("invalid signature size")
        return self


class _Sender(Record):
    sender: Name


def _algorithm(public_key: PublicKey) -> Algorithm:
    if isinstance(public_key, ed25519.Ed25519PublicKey):
        return "Ed25519"
    if isinstance(public_key, mldsa.MLDSA65PublicKey):
        return "ML-DSA-65"
    raise ValueError("unsupported signing key")


def key_fingerprint(public_key: PublicKey) -> str:
    """Hash the algorithm identifier and raw public key in a separate domain."""
    algorithm = _algorithm(public_key)
    return hashlib.sha256(b"medcontrol:signing-key:v1\0" + algorithm.encode()
                          + b"\0" + public_key.public_bytes_raw()).hexdigest()


def _artifact_digests(artifacts: Mapping[str, bytes]) -> tuple[ArtifactDigest, ...]:
    if not isinstance(artifacts, Mapping) or not artifacts:
        raise ValueError("artifact bytes are required")
    result = []
    for name, data in artifacts.items():
        if type(data) is not bytes:
            raise ValueError("artifact contents must be bytes")
        result.append(ArtifactDigest(name=name, sha256=hashlib.sha256(data).hexdigest()))
    return tuple(sorted(result, key=lambda digest: digest.name))


def _signature_input(manifest: RoundManifest) -> dict:
    return {"domain": "medcontrol:round-manifest:v1", "manifest": manifest.model_dump(mode="json")}


def sign_manifest(private_key: PrivateKey, *, round_id: str, sender: str, recipient: str,
                  purpose: str, message_id: str,
                  artifacts: Mapping[str, bytes]) -> SignedManifest:
    if not isinstance(private_key, (ed25519.Ed25519PrivateKey, mldsa.MLDSA65PrivateKey)):
        raise ValueError("unsupported signing key")
    public_key = private_key.public_key()
    manifest = RoundManifest(schema_version=1, round_id=round_id, sender=sender, recipient=recipient, purpose=purpose,
                             message_id=message_id, key_id=key_fingerprint(public_key),
                             algorithm=_algorithm(public_key), artifacts=_artifact_digests(artifacts))
    return SignedManifest(manifest=manifest, signature=crypto.sign(_signature_input(manifest), private_key).hex())


class TrustedKeyRegistry:
    """One active signing key per sender, provisioned by a trusted administrator.

    Rotation retires the previous key immediately. Revocation removes the active
    key. Retired fingerprints cannot be reused in this live registry.
    """

    def __init__(self):
        self._active: dict[str, PublicKey] = {}
        self._used: set[str] = set()
        self._lock = RLock()

    def register(self, sender: str, public_key: PublicKey) -> str:
        sender = _Sender(sender=sender).sender
        fingerprint = key_fingerprint(public_key)
        with self._lock:
            if sender in self._active or fingerprint in self._used:
                raise ValueError("sender already registered or key already provisioned")
            self._active[sender] = public_key
            self._used.add(fingerprint)
        return fingerprint

    def rotate(self, sender: str, public_key: PublicKey) -> str:
        sender = _Sender(sender=sender).sender
        fingerprint = key_fingerprint(public_key)
        with self._lock:
            if sender not in self._active or fingerprint in self._used:
                raise ValueError("rotation requires an active sender and a fresh key")
            self._active[sender] = public_key
            self._used.add(fingerprint)
        return fingerprint

    def revoke(self, sender: str) -> None:
        sender = _Sender(sender=sender).sender
        with self._lock:
            if sender not in self._active:
                raise ValueError("sender has no active key")
            del self._active[sender]


def verify_manifest(signed: SignedManifest, registry: TrustedKeyRegistry, *,
                    expected_round_id: str, expected_sender: str, expected_recipient: str,
                    expected_purpose: str, artifacts: Mapping[str, bytes]) -> RoundManifest:
    """Verify the signature, exact expected context and complete artifact bundle."""
    signed = SignedManifest.model_validate(signed)
    manifest = signed.manifest
    with registry._lock:
        expected = (expected_round_id, expected_sender, expected_recipient, expected_purpose)
        actual = (manifest.round_id, manifest.sender, manifest.recipient, manifest.purpose)
        if actual != expected:
            raise ValueError("manifest context mismatch")
        key = registry._active.get(manifest.sender)
        if key is None or manifest.algorithm != _algorithm(key) or manifest.key_id != key_fingerprint(key):
            raise ValueError("manifest signing key is not trusted")
        try:
            crypto.verify(_signature_input(manifest), bytes.fromhex(signed.signature), key)
        except InvalidSignature:
            raise ValueError("invalid manifest signature") from None
        if manifest.artifacts != _artifact_digests(artifacts):
            raise ValueError("artifact digest mismatch")
    return manifest


class ReplayLedger:
    """Durably accept one verified message per logical slot, independent of key rotation."""

    def __init__(self, path: str | Path):
        self._path = Path(path).resolve()
        with closing(self._connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS accepted (
                    sender TEXT NOT NULL,
                    message_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    round_id TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    PRIMARY KEY (sender, message_id),
                    UNIQUE (sender, recipient, round_id, purpose)
                )
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=30)

    def verify_and_consume(self, signed: SignedManifest, registry: TrustedKeyRegistry, *,
                           expected_round_id: str, expected_sender: str, expected_recipient: str,
                           expected_purpose: str, artifacts: Mapping[str, bytes]) -> RoundManifest:
        """Reverify and atomically claim before publishing any processed output.

        For encrypted messages the caller first verifies and decrypts, then calls
        this method. A failure during decryption leaves the slot available.
        """
        # Hold trust configuration stable through commit so a concurrent rotation
        # cannot retire the signing key between verification and acceptance.
        with registry._lock:
            manifest = verify_manifest(signed, registry, expected_round_id=expected_round_id,
                                       expected_sender=expected_sender, expected_recipient=expected_recipient,
                                       expected_purpose=expected_purpose, artifacts=artifacts)
            try:
                with closing(self._connect()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("INSERT INTO accepted VALUES (?, ?, ?, ?, ?)",
                               (manifest.sender, manifest.message_id, manifest.recipient,
                                manifest.round_id, manifest.purpose))
            except sqlite3.IntegrityError:
                raise ValueError("replayed message or round slot already accepted") from None
        return manifest
