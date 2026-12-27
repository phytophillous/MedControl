# Local evaluation

Run from the repository root after [installation](INSTALLATION.md).

```python
from medcontrol import MedControl

mc = MedControl()
exp = mc.load_data("examples/predictions.csv", source="synthetic-v1")
result = mc.evaluate(exp, ["error_overlap", "brier_score", "ece"])
print(result.endpoints["target"]["pairs"])
result.export("report.json")
```

The two toy models share one error across two cases and two cases have at least one error. The overlap is 0.5. This fixture demonstrates arithmetic only.
