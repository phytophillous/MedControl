import pytest

from medcontrol.adapters import load


def test_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from medcontrol.api import create_app
    audit = []
    client = TestClient(create_app({"reader-token":"reader","writer-token":"researcher"},
                                   audit.append, limit=4096))
    assert client.post("/datasets").status_code == 401
    client.headers["Authorization"] = "Bearer reader-token"
    assert client.post("/datasets").status_code == 403
    client.headers["Authorization"] = "Bearer writer-token"
    assert client.post("/datasets", content=b"a"*5000).status_code == 413
    res = client.post("/datasets",json={"case_id":"sensitive"})
    assert res.status_code == 422 and "sensitive" not in res.text
    data = load("examples/predictions.csv")
    dataset = client.post("/datasets",json=data.model_dump(mode="json")).json()["id"]
    model = client.post("/models",json=dict(agent_id="a",model_version="1"))
    assert model.status_code == 200
    exp = client.post("/experiments",json={"dataset_id":dataset}).json()["id"]
    assert client.get("/experiments/"+exp).status_code == 200
    report = client.post("/evaluations",json={"experiment_id":exp}).json()["id"]
    client.headers["Authorization"] = "Bearer reader-token"
    assert client.get("/reports/"+report).json()["endpoints"]["target"]["pairs"][0]["matched"] == 2
    assert "sensitive" not in str(audit) and "writer-token" not in str(audit)


def test_dashboard():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file("../app/dashboard.py", default_timeout=15).run()
    assert not app.exception
    assert len(app.tabs) == 3
    app.button[0].click().run()
    assert not app.exception
