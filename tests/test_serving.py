import numpy as np
from fastapi.testclient import TestClient

from mlops.serving import create_app


def client(bundle):
    return TestClient(create_app(bundle))


def test_health_and_ready(bundle):
    with client(bundle) as c:
        assert c.get("/healthz").json() == {"status": "ok"}
        assert c.get("/readyz").json()["model_version"] == "test"


def test_predict(bundle):
    with client(bundle) as c:
        r = c.post("/predict", json={"instances": np.zeros((3, 8)).tolist()})
        assert r.status_code == 200
        body = r.json()
        assert len(body["churn_probability"]) == 3
        assert all(0 <= p <= 1 for p in body["churn_probability"])


def test_rejects_wrong_feature_count(bundle):
    with client(bundle) as c:
        assert c.post("/predict", json={"instances": [[1.0, 2.0]]}).status_code == 422


def test_metrics_and_drift_gauge(bundle, monkeypatch):
    monkeypatch.setattr("mlops.serving.DRIFT_EVERY", 10)
    monkeypatch.setattr("mlops.serving.DRIFT_WINDOW", 100)
    rng = np.random.default_rng(1)
    with client(bundle) as c:
        for _ in range(4):
            data = (rng.normal(size=(40, 8)) + 3.0).tolist()
            assert c.post("/predict", json={"instances": data}).status_code == 200
        text = c.get("/metrics").text
    assert 'inference_requests_total{status="ok"} 4.0' in text
    assert "model_feature_psi{feature=" in text
    assert 'model_info{version="test"} 1.0' in text
