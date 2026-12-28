from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from medcontrol.api import TeamGrant, create_app
from medcontrol.core.schemas import Model
from medcontrol.federated import RoundContract, SiteCohort, summarize_site
from medcontrol.adapters import load


def clients(**kwargs):
    audit = []
    app = create_app({
        "write-a": TeamGrant(team_id="team-a", role="researcher"),
        "write-b": TeamGrant(team_id="team-b", role="researcher"),
        "read-a": TeamGrant(team_id="team-a", role="reader"),
        "review-a": TeamGrant(team_id="team-a", role="reviewer"),
        "review-b": TeamGrant(team_id="team-b", role="reviewer"),
    }, audit.append, **kwargs)
    return app, audit


def test_oversized_numeric_benchmark_is_rejected():
    import json
    app,_ = clients()
    with open("benchmarks/demo.json",encoding="utf-8") as file:
        submission = json.load(file)
    submission["budgets"] = [10**400]
    with TestClient(app) as client:
        response = request(client,"POST","/benchmarks/evaluations","write-a",json=submission)
    assert response.status_code == 422
    assert "exceeds" in response.json()["detail"]


def request(client, method, path, credential, **kwargs):
    return client.request(method, path, headers={"Authorization": f"Bearer {credential}"}, **kwargs)


def dataset(client):
    data = load("examples/predictions.csv")
    response = request(client, "POST", "/datasets", "write-a", json=data.model_dump(mode="json"))
    assert response.status_code == 200
    return response.json()["id"], data


def review(client, dataset_id):
    response = request(client, "POST", "/reviews", "write-a", json={
        "dataset_id": dataset_id, "label": "target", "agent": "a", "monitor": "b",
        "budget": 2,
    })
    assert response.status_code == 200
    return "/reviews/" + response.json()["id"]


def test_team_scoped_review_roles_and_session_feedback():
    app, audit = clients()
    with TestClient(app) as client:
        dataset_id, data = dataset(client)
        review_path = review(client, dataset_id)
        assert request(client, "POST", "/experiments", "write-b", json={
            "dataset_id": dataset_id}).status_code == 404
        assert request(client, "POST", "/datasets", "review-a",
                       json=data.model_dump(mode="json")).status_code == 403
        assert request(client, "GET", review_path, "review-b").status_code == 404
        assert request(client, "GET", review_path + "/next", "read-a").status_code == 403
        assert request(client, "GET", review_path, "review-a").json() == {
            "revision": 0, "total": 2, "remaining": 2}
        item = request(client, "GET", review_path + "/next", "review-a").json()
        assert item["revision"] == 0
        assert item["item"]["key"] not in {row.case_id for row in data.rows}
        assert "reference" not in str(item)
        payload = {"revision": 0, "decision": {"key": item["item"]["key"],
                                               "action": "accept", "duration_s": 1}}
        # Two clients may attempt the same decision concurrently.
        def submit(_):
            with TestClient(app) as second:
                return request(second, "POST", review_path + "/feedback", "review-a",
                               json=payload).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(submit, range(2))) == [200, 409]
        assert request(client, "POST", review_path + "/feedback", "review-a",
                       json=payload).status_code == 409
        assert request(client, "GET", review_path + "/next", "review-a").json()["revision"] == 1
        history = request(client, "GET", review_path + "/history", "write-a").json()
        export = request(client, "GET", review_path + "/export", "review-a").json()
        assert history == export == {"revision": 1, "feedback": [
            {"key": item["item"]["key"], "action": "accept", "reason": None,
             "correction": None, "duration_s": 1.0}]}
        assert request(client, "GET", review_path + "/export", "read-a").status_code == 403
        # Original dataset evaluation remains identical to the submitted panel.
        exp = request(client, "POST", "/experiments", "write-a",
                      json={"dataset_id": dataset_id}).json()["id"]
        report = request(client, "POST", "/evaluations", "write-a",
                         json={"experiment_id": exp}).json()["id"]
        report_path = "/reports/" + report
        assert request(client, "GET", report_path, "read-a").status_code == 200
        assert request(client, "GET", report_path, "write-b").status_code == 404
        assert request(client, "GET", report_path, "review-a").status_code == 403
        assert request(client, "GET", report_path, "write-a").json()["manifest"]["sha256"] == data.manifest["sha256"]
    assert item["item"]["key"] not in str(audit)
    assert "write-a" not in str(audit) and dataset_id not in str(audit)


def test_capacity_and_fixed_retention_across_sessions():
    now = [0.]
    app, _ = clients(retention=10, clock=lambda: now[0], capacity=3)
    with TestClient(app) as client:
        dataset_id, _ = dataset(client)
        review_path = review(client, dataset_id)
        now[0] = 9
        assert request(client, "GET", review_path, "review-a").status_code == 200
        assert request(client, "POST", "/models", "write-b",
                       json={"agent_id": "x", "model_version": "v1"}).status_code == 200
        assert request(client, "POST", "/models", "write-b",
                       json={"agent_id": "y", "model_version": "v1"}).status_code == 429
    now[0] = 10
    with TestClient(app) as client:
        assert request(client, "GET", review_path, "review-a").status_code == 404
        assert request(client, "POST", "/experiments", "write-a",
                       json={"dataset_id": dataset_id}).status_code == 404
        assert request(client, "POST", "/models", "write-b",
                       json={"agent_id": "y", "model_version": "v1"}).status_code == 200


def test_federated_and_benchmark_evaluations():
    app, _ = clients()
    data = load("examples/predictions.csv")
    # Use model metadata from the stored sample without forwarding individual rows.
    first, second = (next(r for r in data.rows if r.agent_id == name) for name in ("a", "b"))
    site = SiteCohort(site_id="example-site", cohort_id="example-cohort")
    contract = RoundContract(round_id="example-round", task=first.task, endpoint=first.label,
                             first=Model(agent_id=first.agent_id, model_version=first.model_version,
                                         role=first.role),
                             second=Model(agent_id=second.agent_id, model_version=second.model_version,
                                          role=second.role),
                             class_mapping=tuple(str(i) for i in range(first.n_classes)),
                             reference_definition="synthetic", expected_sites=(site,))
    summary = summarize_site(contract, site, data.rows).model_dump_json()
    payload = {"contract": contract.model_dump(mode="json"), "payloads": [summary]}
    with TestClient(app) as client:
        response = request(client, "POST", "/federated/evaluations", "write-a", json=payload)
        assert response.status_code == 200
        path = "/reports/" + response.json()["id"]
        report = request(client, "GET", path, "read-a").json()
        assert report["counts"]["matched"] == 2 and report["exchanged_bytes"] == len(summary.encode())
        assert request(client, "GET", path, "write-b").status_code == 404
        duplicate = {**payload, "payloads": [summary, summary]}
        assert request(client, "POST", "/federated/evaluations", "write-a", json=duplicate).status_code == 422
        def observation(key):
            return {"key": key, "prediction": 0, "monitor": 1, "uncertainty": .5, "reference": 1}
        submission = {
            "source": "synthetic", "task": "demo", "models": ["a", "b"], "seed": 1,
            "budgets": [0, 1], "sensitivity": .8, "induced": .05,
            "development": [observation("dev")], "batches": [[observation("test")]],
        }
        run = request(client, "POST", "/benchmarks/evaluations", "write-a", json=submission)
        assert run.status_code == 200
        report = request(client, "GET", "/reports/" + run.json()["id"], "read-a").json()
        assert len(report["runs"]) == 18 and "development" not in report["config"]
        oversized = {**submission, "budgets": list(range(21))}
        assert request(client, "POST", "/benchmarks/evaluations", "write-a", json=oversized).status_code == 422


def test_body_limit_and_redacted_errors():
    app, audit = clients(limit=256)
    with TestClient(app) as client:
        malformed = request(client, "POST", "/datasets", "write-a",
                            json={"rows": [{"case_id": "private-data"}]})
        assert malformed.status_code == 422 and "private-data" not in malformed.text
        assert request(client, "POST", "/datasets", "write-a",
                       content=b"x"*300).status_code == 413
        streamed = request(client, "POST", "/datasets", "write-a",
                           content=iter([b"a"*140, b"b"*140]))
        assert streamed.status_code == 413
        assert request(client, "GET", "/reports/secret-path", "write-a").status_code == 404
    assert "private-data" not in str(audit) and "secret-path" not in str(audit)
