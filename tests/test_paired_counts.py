import itertools
import math

import pytest

from medcontrol.core.paired_counts import paired_dependence
from medcontrol.differential_privacy import _metrics
from medcontrol.privacy import Summary, aggregate


@pytest.mark.parametrize("joint", [168, 10**18 - 1])
def test_extreme_nonconstant_tables_keep_exact_correlation(joint):
    cells = (1, 0, 0, joint)
    assert paired_dependence(cells)["phi"] == 1
    assert _metrics(cells).phi == 1
    assert aggregate([Summary(("test",), cells)])["phi"] == 1
    assert paired_dependence((0, 1, joint, 0))["phi"] == -1
    assert paired_dependence((0, 0, 0, joint))["phi"] is None


def test_all_small_tables_match_determinant_oracle():
    for cells in itertools.product(range(8), repeat=4):
        a, b, c, d = cells
        result = paired_dependence(cells)
        denominator = (a+b)*(a+c)*(b+d)*(c+d)
        expected = (a*d-b*c)/math.sqrt(denominator) if denominator else None
        if expected is None:
            assert result["phi"] is None
        else:
            assert result["phi"] == pytest.approx(expected, abs=1e-12)
            assert -1 <= result["phi"] <= 1
