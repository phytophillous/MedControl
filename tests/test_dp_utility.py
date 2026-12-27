from examples.dp_utility import utility


def test_synthetic_utility_grid_is_reproducible():
    rows = utility()
    assert rows == utility()
    assert len(rows) == 12
    assert {(r["patients"], r["epsilon"]) for r in rows} == {
        (n, epsilon) for n in (20, 100, 1000) for epsilon in (0.1, 0.5, 1.0, 2.0)
    }
    for row in rows:
        assert row["delta"] == 0
        assert 0 <= row["median_relative_l1"] <= row["p95_relative_l1"]
        assert 0 <= row["undefined_joint_error_fraction"] <= 1
