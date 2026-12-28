"""Numerically stable dependence estimates from a paired integer error table."""
import math


def paired_dependence(cells: tuple[int, int, int, int]) -> dict[str, float | None]:
    """Use cell order neither, second only, first only, both; null if undefined."""
    neither, second_only, first_only, joint = cells
    n = sum(cells)
    first = first_only + joint
    second = second_only + joint
    union = first_only + second_only + joint

    def ratio(a: int, b: int) -> float | None:
        return a / b if b else None

    # Compute the determinant and marginal products exactly before conversion
    # to float. This preserves nonconstant margins in highly imbalanced tables.
    denominator = first * (n - first) * second * (n - second)
    determinant = neither * joint - second_only * first_only
    phi = (math.copysign(math.sqrt(determinant * determinant / denominator),
                         -1.0 if determinant < 0 else 1.0) if denominator else None)
    return {
        "agent_error": ratio(first, n), "monitor_error": ratio(second, n),
        "joint_error": ratio(joint, n), "phi": phi, "jaccard": ratio(joint, union),
        "p_monitor_given_agent": ratio(joint, first),
        "p_agent_given_monitor": ratio(joint, second),
    }
