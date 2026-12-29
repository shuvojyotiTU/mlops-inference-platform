"""FastAPI inference service with Prometheus metrics and live drift monitoring."""

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, Field

from mlops.drift import drift_report

MODEL_DIR = Path(os.getenv("MODEL_DIR", "model"))
DRIFT_WINDOW = int(os.getenv("DRIFT_WINDOW", "500"))
DRIFT_EVERY = int(os.getenv("DRIFT_EVERY", "50"))


class PredictRequest(BaseModel):
    instances: list[list[float]] = Field(min_length=1, max_length=256)


class PredictResponse(BaseModel):
    model_version: str
    churn_probability: list[float]
    churn_prediction: list[int]


class ModelState:
    """Holds model, reference distributions and the rolling window used for drift."""

    def __init__(self) -> None:
        self.model = None
        self.metadata: dict = {}
        self.reference: dict = {}
        self.window: deque[list[float]] = deque(maxlen=DRIFT_WINDOW)
        self.since_check = 0
        self.lock = threading.Lock()

    def load(self, model_dir: Path) -> None:
        self.model = joblib.load(model_dir / "model.joblib")
        self.metadata = json.loads((model_dir / "metadata.json").read_text())
        self.reference = json.loads((model_dir / "reference.json").read_text())


def create_app(model_dir: Path | None = None) -> FastAPI:
    registry = CollectorRegistry()
    requests_total = Counter(
        "inference_requests_total", "Prediction requests", ["status"], registry=registry
    )
    latency = Histogram(
        "inference_latency_seconds",
        "Prediction latency",
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
        registry=registry,
    )
    predictions = Counter(
        "inference_predictions_total", "Predictions by class", ["label"], registry=registry
    )
    drift_gauge = Gauge(
        "model_feature_psi",
        "Population Stability Index per feature",
        ["feature"],
        registry=registry,
    )
    model_info = Gauge("model_info", "Loaded model", ["version"], registry=registry)
    state = ModelState()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        state.load(model_dir or MODEL_DIR)
        model_info.labels(version=state.metadata["model_version"]).set(1)
        yield

    app = FastAPI(title="churn-inference", version="1.0.0", lifespan=lifespan)
    app.state.model_state = state

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> dict:
        if state.model is None:
            raise HTTPException(status_code=503, detail="model not loaded")
        return {"status": "ready", "model_version": state.metadata["model_version"]}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    @app.post("/predict", response_model=PredictResponse)
    def predict(req: PredictRequest, request: Request) -> PredictResponse:
        start = time.perf_counter()
        n_features = len(state.metadata["features"])
        if any(len(row) != n_features for row in req.instances):
            requests_total.labels(status="invalid").inc()
            raise HTTPException(
                status_code=422, detail=f"each instance needs {n_features} features"
            )
        X = np.asarray(req.instances, dtype=float)
        proba = state.model.predict_proba(X)[:, 1]
        labels = (proba >= 0.5).astype(int)
        for label in labels:
            predictions.labels(label=str(int(label))).inc()
        _update_drift(state, X, drift_gauge)
        requests_total.labels(status="ok").inc()
        latency.observe(time.perf_counter() - start)
        return PredictResponse(
            model_version=state.metadata["model_version"],
            churn_probability=[round(float(p), 6) for p in proba],
            churn_prediction=[int(x) for x in labels],
        )

    return app


def _update_drift(state: ModelState, X: np.ndarray, gauge: Gauge) -> None:
    with state.lock:
        state.window.extend(X.tolist())
        state.since_check += len(X)
        if state.since_check < DRIFT_EVERY or len(state.window) < DRIFT_WINDOW // 2:
            return
        state.since_check = 0
        report = drift_report(state.reference, state.metadata["features"], np.asarray(state.window))
    for feature, value in report.items():
        gauge.labels(feature=feature).set(value)


def app_factory() -> FastAPI:
    return create_app()
