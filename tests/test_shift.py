import pytest
from medcontrol.robustness import shift, detection, drift


def test_shift():
    assert shift([1,1], [1,1], [0]) == {"wasserstein": 0, "psi": 0}
    assert shift([0,0], [1,1], [.5])["psi"] > 0
    assert shift([0,0], [1,1], [.5])["wasserstein"] == 1
    assert detection([1,0,0,1], 2, .5) == {"false_alarm_rate": .5, "delay": 1}
    assert detection([0,0], 1, .5)["delay"] is None
    assert drift({"ece": .2}, {"ece": .4})["ece"] == .2


@pytest.mark.parametrize("a,b,c", [([], [1], [0]), ([1], [2], [1,0]), ([0], [float("nan")], [1])])
def test_invalid(a,b,c):
    with pytest.raises(ValueError):
        shift(a,b,c)
