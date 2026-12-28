import pytest

pytest.importorskip("cryptography")

from medcontrol.crypto_benchmark import benchmark


def test_repeated_benchmark():
    report = benchmark(2, 32)
    results = {row["algorithm"]: row for row in report["results"]}
    assert set(results) == {"Ed25519", "ML-DSA-65", "X25519", "ML-KEM-768",
                            "HPKE-X25519", "HPKE-ML-KEM-768"}
    for row in results.values():
        assert row["repetitions"] == 2
        assert 0 < row["elapsed_ns"]["min"] <= row["elapsed_ns"]["median"] <= row["elapsed_ns"]["max"]
        assert row["cpu_ns"]["min"] >= 0
        assert row["public_bytes"]["min"] > 0
    assert results["HPKE-X25519"]["payload_bytes"]["min"] == 32 + 32 + 16
    assert results["HPKE-ML-KEM-768"]["payload_bytes"]["min"] == 32 + 1088 + 16
    with pytest.raises(ValueError):
        benchmark(1)
