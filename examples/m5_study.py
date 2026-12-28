"""Run the prespecified synthetic M5 study and export JSON."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform

from medcontrol.evaluation.m5 import load_study, run_study, verify_study_lock


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/m5_synthetic.json"))
    parser.add_argument("--lock", type=Path, help="Verify a frozen study manifest before execution")
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()
    if args.lock is not None:
        verify_study_lock(args.config,args.lock)
    report = run_study(load_study(args.config))
    report["input_sha256"] = sha256(args.config.read_bytes()).hexdigest()
    report["environment"] = {name:version(name) for name in ("medcontrol","numpy","scipy","pydantic")}
    report["environment"]["python"] = platform.python_version()
    if args.summary_only:
        report.pop("runs")
    print(json.dumps(report,indent=2,allow_nan=False))
