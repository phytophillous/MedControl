import json
import pytest

from medcontrol import MedControl
from medcontrol.scenarios import Condition

ROW = dict(agent_id="a", model_version="v1", prediction=1, reference_label=0,
           case_id="synthetic", task="toy", probability=.8)


def test_sdk(tmp_path):
    class Demo:
        def predictions(self):
            return [ROW, ROW | dict(agent_id="b", role="monitor"),
                    ROW | dict(label="second", reference_label=None)]
    mc = MedControl()
    mc.register_model("demo", Demo())
    exp = mc.collect("demo", source="fixture")
    result = mc.evaluate(exp, metrics=["brier_score", "error_overlap"])
    path = tmp_path / "report.json"
    result.export(path)
    assert json.loads(path.read_text()) == json.loads(result.report())
    assert "synthetic" not in result.report()
    assert result.endpoints["target"]["pairs"][0]["error_overlap"] == 1
    assert result.endpoints["target"]["patterns"] == {"11": 1}
    assert result.endpoints["second"]["models"]["a"]["brier_score"] is None
    with pytest.raises(ValueError):
        mc.register_model("demo", Demo())
    with pytest.raises(ValueError):
        mc.evaluate(exp, metrics=["residual_risk"])


def test_simulation():
    mc = MedControl()
    args = dict(condition=Condition(), protocols=["A_none","B_random"], budget=0, seed=3, batches=5)
    assert mc.simulate(**args)["B_random"]["residual_risk"] == pytest.approx(.2)


def test_ensemble_without_labels():
    mc = MedControl()
    data = mc.load_data([ROW | dict(agent_id=str(i),prediction=i%2,reference_label=None)
                         for i in range(3)])
    result = mc.evaluate(data).endpoints["target"]
    assert result["patterns"] == {}
    assert result["ensemble_disagreement"] == pytest.approx(2/3)
