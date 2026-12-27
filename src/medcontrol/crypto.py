"""Optional local integrity operations delegated to cryptography."""
import json
from time import perf_counter_ns, process_time_ns
import tracemalloc

from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem, x25519


def _payload(manifest: dict) -> bytes:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sign(manifest: dict, private_key) -> bytes:
    return private_key.sign(_payload(manifest))


def verify(manifest: dict, signature: bytes, trusted_key) -> None:
    """Raise InvalidSignature if verification fails."""
    trusted_key.verify(signature, _payload(manifest))


def trial() -> list[dict]:
    """Ephemeral local round trips including generation. Python memory excludes native allocations."""
    if tracemalloc.is_tracing():
        raise RuntimeError("run in a separate process without active tracing")
    rows = []
    for algorithm, factory in (("Ed25519",ed25519.Ed25519PrivateKey),
                               ("ML-DSA-65",mldsa.MLDSA65PrivateKey),
                               ("X25519",x25519.X25519PrivateKey),
                               ("ML-KEM-768",mlkem.MLKEM768PrivateKey)):
        tracemalloc.start()
        try:
            t, cpu = perf_counter_ns(), process_time_ns()
            key = factory.generate()
            public = key.public_key()
            if algorithm == "X25519":
                peer = factory.generate()
                wire = peer.public_key().public_bytes_raw()
                if peer.exchange(public) != key.exchange(peer.public_key()):
                    raise RuntimeError("exchange failed")
            elif algorithm == "ML-KEM-768":
                secret, wire = public.encapsulate()
                if secret != key.decapsulate(wire):
                    raise RuntimeError("encapsulation failed")
            else:
                wire = sign({"trial":1}, key)
                verify({"trial":1}, wire, public)
            rows.append(dict(algorithm=algorithm, elapsed_ns=perf_counter_ns()-t,
                             cpu_ns=process_time_ns()-cpu, python_peak=tracemalloc.get_traced_memory()[1],
                             public_bytes=len(public.public_bytes_raw()), payload_bytes=len(wire),
                             private_bytes=len(key.private_bytes_raw())))
        finally:
            tracemalloc.stop()
    return rows
