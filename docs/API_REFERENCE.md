# SDK

MedControl.load_data(data, source=...) accepts [these formats](DATA_FORMATS.md). Experiment.rows is immutable. Experiment.manifest records provenance and versions. Call register_model(name, adapter) with an object implementing predictions() that yields records. collect(*names, source=...) executes registered adapters locally.

evaluate(experiment, metrics=None, bins=10) returns Results with manifest and endpoints. report() returns JSON and export(path) writes it. Metric selection filters report fields while retaining counts and pattern metadata. See [methods](RESEARCH_METHODOLOGY.md).

simulate(condition, protocols, budget, seed, batches, tables=None) wraps the paired simulator. Supply a scenarios.Condition and protocol names such as A_none and B_random. Fit H tables on development batches only. Residual risk requires a release and review mechanism.

[1.0 functions](V1_API.md) remain available.
