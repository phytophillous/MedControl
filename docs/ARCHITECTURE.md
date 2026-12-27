# Architecture

The 1.0 simulator and paired chest study remain at their original import paths. See [audit](AUDIT.md) and [signature inventory](V1_API.md). The package root exports MedControl. No web, imaging framework or cryptographic library is needed by the simulator.

* adapters → core.schemas → reliability → sdk for local model records. Pairwise statistics reuse evidence.dependence.
* review isolates public case attributes from outcomes. evaluation splits references, fits development history and reuses statistics.bootstrap_mean. robustness measures numeric drift.
* imaging handles external masks and boxes. privacy pools count tables locally. crypto is an optional dependency boundary.
* The optional FastAPI factory and Streamlit script use the same local SDK. The static 1.0 dashboard is independent.

Avoid changing signed-off studies in place. Extend with separate seeds, protocols, outputs, data licenses, tests and manifests.
