"""Synthetic plaintext and encrypted demonstrations."""
import argparse

from medcontrol.core.schemas import Model, Prediction
from medcontrol.federated import RoundContract, SiteCohort, aggregate_round, summarize_site


def demo_cohorts():
    sites = tuple(SiteCohort(site_id=f"site-{i}", cohort_id=f"synthetic-{i}")
                  for i in range(1, 4))
    models = (Model(agent_id="draft", model_version="1"),
              Model(agent_id="monitor", model_version="1", role="monitor"))
    contract = RoundContract(
        round_id="example-1", task="synthetic", endpoint="target",
        first=models[0], second=models[1], class_mapping=("negative", "positive"),
        reference_definition="synthetic ground truth", expected_sites=sites,
    )
    # Each tuple contains reference, draft and monitor predictions.
    # None as a prediction means that model did not report the case.
    cohorts = (
        [(0, 0, 0), (1, 0, 0)],
        [(0, 1, 0), (0, 0, 1), (None, 0, 1)],
        [(0, 0, 0), (1, 0, 1), (1, 0, 0), (0, 0, None)],
    )
    local_cohorts = []
    for site, cohort in zip(sites, cohorts):
        rows = [
            Prediction(**model.model_dump(), case_id=f"local-{index}",
                       task=contract.task, label=contract.endpoint,
                       reference_label=reference, prediction=prediction)
            for index, (reference, first, second) in enumerate(cohort)
            for model, prediction in zip(models, (first, second))
            if prediction is not None
        ]
        local_cohorts.append((site, rows))
    return contract,local_cohorts


def main(secure: bool = False) -> None:
    contract,local_cohorts = demo_cohorts()
    if secure:
        from medcontrol.secure_aggregation import secure_round
        report = secure_round(contract, local_cohorts)
    else:
        report = aggregate_round(contract, [
            summarize_site(contract, site, rows).model_dump_json()
            for site, rows in local_cohorts
        ])
    print(report.model_dump_json(indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--secure", action="store_true")
    main(parser.parse_args().secure)
