"""Repeated local cryptographic benchmarks with a fixed synthetic payload."""
from collections import defaultdict
from importlib.metadata import version
import platform
import statistics
from time import perf_counter_ns, process_time_ns
import tracemalloc

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519

from .crypto import trial


def _hpke_trial(payload: bytes) -> list[dict]:
    rows = []
    for name, kem, factory in (
        ("HPKE-X25519", hpke.KEM.X25519, x25519.X25519PrivateKey),
        ("HPKE-ML-KEM-768", hpke.KEM.MLKEM768, mlkem.MLKEM768PrivateKey),
    ):
        tracemalloc.start()
        try:
            wall, cpu = perf_counter_ns(), process_time_ns()
            key = factory.generate()
            public = key.public_key()
            suite = hpke.Suite(kem, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
            ciphertext = suite.encrypt(payload, public, info=b"medcontrol-benchmark-v1")
            if suite.decrypt(ciphertext, key, info=b"medcontrol-benchmark-v1") != payload:
                raise RuntimeError("HPKE round trip failed")
            rows.append({
                "algorithm": name, "elapsed_ns": perf_counter_ns() - wall,
                "cpu_ns": process_time_ns() - cpu, "python_peak": tracemalloc.get_traced_memory()[1],
                "public_bytes": len(public.public_bytes_raw()), "payload_bytes": len(ciphertext),
                "private_bytes": len(key.private_bytes_raw()),
                "plaintext_bytes": len(payload),
            })
        finally:
            tracemalloc.stop()
    return rows


def benchmark(repetitions: int = 30, payload_size: int = 1024) -> dict:
    """Measure whole round trips after a warm-up. No keys or messages are exported."""
    if type(repetitions) is not int or repetitions < 2:
        raise ValueError("at least two repetitions required")
    if type(payload_size) is not int or not 1 <= payload_size <= 1_000_000:
        raise ValueError("payload size outside benchmark range")
    if tracemalloc.is_tracing():
        raise RuntimeError("run in a separate process without active tracing")
    payload = b"\x00" * payload_size
    trial()
    _hpke_trial(payload)
    samples = defaultdict(list)
    for _ in range(repetitions):
        for row in trial() + _hpke_trial(payload):
            samples[row["algorithm"]].append(row)
    results = []
    for algorithm, rows in samples.items():
        summary = {"algorithm": algorithm, "repetitions": repetitions}
        for field in ("elapsed_ns", "cpu_ns", "python_peak"):
            values = [r[field] for r in rows]
            summary[field] = {
                "median": statistics.median(values),
                "p95": sorted(values)[(95 * len(values) + 99) // 100 - 1],
                "min": min(values), "max": max(values),
            }
        for field in ("public_bytes", "private_bytes", "payload_bytes", "plaintext_bytes"):
            if field in rows[0]:
                values = [r[field] for r in rows]
                summary[field] = {"min": min(values), "max": max(values)}
        results.append(summary)
    return {
        "python": platform.python_version(), "system": platform.system(),
        "machine": platform.machine(), "processor": platform.processor(),
        "cryptography": version("cryptography"), "payload_size": payload_size,
        "warmup_rounds": 1, "results": results,
    }
