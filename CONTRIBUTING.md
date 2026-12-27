# Contributing

1. `pip install -e ".[dev]"`, then `pytest`. Node.js is optional. Without it, one test that compares the dashboard engine with Python is skipped.
2. Implement new review policies outside the locked modules. Include budget and information-barrier tests.
3. Keep new error mechanisms separate from the locked generator. Document assumptions, agreement patterns and whether exact theory applies.
4. The locked files must not change. A changed design needs a new config, new seeds and a new lock, beside the old ones.
5. Report results that go against a prediction in the same place as those that support it.

Do not add patient data, hospital connections or real clinical actions. Do not describe scripted agents as deceptive or misaligned.
