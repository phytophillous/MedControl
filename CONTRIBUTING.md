# Contributing

1. `pip install -e ".[dev]"`, then `pytest`. Node.js is optional. Without it, one test that compares the dashboard engine with Python is skipped.
2. A new protocol is one row in `TABLES` (`src/medcontrol/oversight.py`). It may use only `PublicView`. Add it to the budget and information-barrier tests.
3. A new error mechanism is one entry in `FAMILIES` (`scenarios.py`). Say how its co-errors agree, and extend `theory.py` or mark it as simulation only.
4. The locked files must not change. A changed design needs a new config, new seeds and a new lock, beside the old ones.
5. Report results that go against a prediction in the same place as those that support it.

Do not add patient data, hospital connections or real clinical actions. Do not describe scripted agents as deceptive or misaligned.
