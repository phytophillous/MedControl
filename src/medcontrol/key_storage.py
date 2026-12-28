"""Optional password-encrypted key serialization for approved local custody."""
from typing import Literal

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem


KeyAlgorithm = Literal["Ed25519", "ML-DSA-65", "ML-KEM-768"]
PRIVATE_TYPES = {
    "Ed25519": ed25519.Ed25519PrivateKey,
    "ML-DSA-65": mldsa.MLDSA65PrivateKey,
    "ML-KEM-768": mlkem.MLKEM768PrivateKey,
}


def export_encrypted_key(private_key, password: bytes) -> bytes:
    """Return encrypted PKCS#8 PEM. The caller manages storage permissions and passwords."""
    if not isinstance(private_key, tuple(PRIVATE_TYPES.values())):
        raise ValueError("unsupported private key")
    if type(password) is not bytes or not password:
        raise ValueError("nonempty password bytes required")
    return private_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password),
    )


def load_encrypted_key(data: bytes, password: bytes, *, algorithm: KeyAlgorithm):
    """Require encrypted PEM and the explicitly expected key family."""
    if algorithm not in PRIVATE_TYPES:
        raise ValueError("unsupported key algorithm")
    if type(data) is not bytes or not data.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"):
        raise ValueError("encrypted PKCS#8 PEM required")
    if type(password) is not bytes or not password:
        raise ValueError("nonempty password bytes required")
    try:
        key = serialization.load_pem_private_key(data, password)
    except (ValueError, TypeError):
        raise ValueError("unable to unlock encrypted private key") from None
    if not isinstance(key, PRIVATE_TYPES[algorithm]):
        raise ValueError("unexpected private key algorithm")
    return key
