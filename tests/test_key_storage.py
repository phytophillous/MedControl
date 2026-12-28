import pytest

pytest.importorskip("cryptography")

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem
from medcontrol.key_storage import export_encrypted_key, load_encrypted_key


@pytest.mark.parametrize("algorithm,factory", [
    ("Ed25519", ed25519.Ed25519PrivateKey),
    ("ML-DSA-65", mldsa.MLDSA65PrivateKey),
    ("ML-KEM-768", mlkem.MLKEM768PrivateKey),
])
def test_encrypted_private_key_round_trip(algorithm, factory):
    key = factory.generate()
    password = b"synthetic-test-password"
    encoded = export_encrypted_key(key, password)
    assert encoded.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----")
    recovered = load_encrypted_key(encoded, password, algorithm=algorithm)
    assert recovered.public_key().public_bytes_raw() == key.public_key().public_bytes_raw()
    with pytest.raises(ValueError):
        load_encrypted_key(encoded, b"wrong", algorithm=algorithm)
    other = "ML-KEM-768" if algorithm != "ML-KEM-768" else "Ed25519"
    with pytest.raises(ValueError, match="algorithm"):
        load_encrypted_key(encoded, password, algorithm=other)
    with pytest.raises(ValueError, match="encrypted"):
        load_encrypted_key(key.private_bytes(serialization.Encoding.PEM,
                           serialization.PrivateFormat.PKCS8, serialization.NoEncryption()),
                           password, algorithm=algorithm)
