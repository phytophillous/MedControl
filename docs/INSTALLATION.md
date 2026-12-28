# Installation

The `2.0.0rc1` candidate can be installed from its local wheel with `python -m pip install medcontrol-2.0.0rc1-py3-none-any.whl`. Use the source archive or checkout for preserved research data, original dashboard, optional app and reproducibility tests. Install optional extras from a checkout using the commands below. The candidate is local and has not been published to a package index. See the [release review](RELEASE_REVIEW.md) for dependency and validation limitations.

Use `python -m pip install -e ".[dev,app,crypto,secure,dp]"` for the non-imaging preview tests. Windows Python 3.11 pins for this combination are in requirements-extras-win311.txt. The real extra remains separate and is only needed for new image inference.

For the optional M6 imaging tests, first install CPU PyTorch with
`python -m pip install "torch==2.15.0" --index-url https://download.pytorch.org/whl/cpu`,
then `python -m pip install -e ".[dev,imaging]"`. The tested MONAI 1.6.2 imports successfully with PyTorch 2.15.0+cpu; PyTorch 2.16 removes TorchScript interfaces still used by that MONAI release. The imaging extra constrains this compatibility range. To recreate the full Windows imaging preview use requirements-imaging-win311.txt after installing the CPU wheel. No GPU or new model training is required for the imaging tests.

From a checkout create a virtual environment with Python 3.11+ using `python -m venv .venv`. Activate with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on Linux or WSL. Run `python -m pip install -e ".[dev]"`, `python -m pytest -q` and `medcontrol verify` at the repository root. Node enables the dashboard parity test. No GPU is required.

The original requirements-lock.txt records the Linux Python 3.12 study environment. For this preview, requirements-win311.txt pins the tested Windows development dependencies. Install it with pip -r before installing the checkout. See the [quickstart](QUICKSTART.md).
