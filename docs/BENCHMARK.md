# CPU and memory benchmark

Measured on 26 December 2026 on a 4-core Linux cloud machine (Intel Xeon, 2.1 GHz, 15 GB, no GPU), Python 3.12.3, one process.

| Step | Wall time | Peak memory |
|---|---|---|
| `medcontrol run`, everything | 45.5 s | 145 MB |
| of which stress grid (2,254 rows) | 42.0 s | |
| of which locked comparisons | 0.4 s | |
| of which locked metrics table | 1.1 s | |
| of which gate panel | 0.5 s | |

`medcontrol run` used 46.1 s of CPU time. `medcontrol real` takes about 2 s. Fetching the 2,848 test X-rays through the API and reading them with four models took about 9 minutes on 4 cores. A 16 GB laptop has ample room. Windows was not measured.
