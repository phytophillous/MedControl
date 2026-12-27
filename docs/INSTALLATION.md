# Installation

Use `python -m pip install -e ".[dev,app,crypto,secure,dp]"` for all preview tests. Windows Python 3.11 pins for this combination are in requirements-extras-win311.txt. The real extra remains separate and is only needed for new image inference.

From a checkout create a virtual environment with Python 3.11+ using `python -m venv .venv`. Activate with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on Linux or WSL. Run `python -m pip install -e ".[dev]"`, `python -m pytest -q` and `medcontrol verify` at the repository root. Node enables the dashboard parity test. No GPU is required.

The original requirements-lock.txt records the Linux Python 3.12 study environment. For this preview, requirements-win311.txt pins the tested Windows development dependencies. Install it with pip -r before installing the checkout. See the [quickstart](QUICKSTART.md).
