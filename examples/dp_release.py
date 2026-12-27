"""Publish a synthetic noisy histogram with a persistent privacy budget."""
import argparse
from pathlib import Path

from medcontrol.differential_privacy import PatientPair, PrivacyLedger


def main(path: Path) -> None:
    # One row per synthetic patient, including unobserved paired outcomes.
    patients = [
        PatientPair(patient_id=f"synthetic-{i}", first_wrong=i % 3 == 0,
                    second_wrong=i % 5 == 0)
        for i in range(100)
    ]
    ledger = PrivacyLedger(path, scope_id="synthetic-demo", total_microepsilon=1_000_000)
    result = ledger.release("paired-errors-v1", patients, microepsilon=500_000)
    print(result.model_dump_json(indent=2))
    print(ledger.budget().model_dump_json(indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ledger", type=Path, help="Local trusted-curator SQLite file")
    main(parser.parse_args().ledger)
