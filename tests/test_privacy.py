import pytest
from medcontrol.adapters import load
from medcontrol.privacy import aggregate, local, noise_trial


def test_local():
    s = local(load("examples/predictions.csv"), "target", "a", "b")
    assert s.cells == (0,1,0,1)
    assert aggregate([s])["joint_error"] == .5
    with pytest.raises(ValueError):
        aggregate([s, local(load("examples/predictions.csv"), "target", "b", "a")])
    assert noise_trial(s, 1, 0) == noise_trial(s, 1, 0)


def test_integrity():
    pytest.importorskip("cryptography")
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric import mldsa
    from medcontrol.crypto import sign, verify, trial
    key = mldsa.MLDSA65PrivateKey.generate()
    sig = sign({"bins": 5}, key)
    verify({"bins": 5}, sig, key.public_key())
    with pytest.raises(InvalidSignature):
        verify({"bins": 6}, sig, key.public_key())
    assert len(trial()) == 4
