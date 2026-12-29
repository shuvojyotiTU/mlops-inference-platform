"""Train the churn model, enforce a quality gate and write a versioned model bundle.

The bundle (model.joblib, metadata.json, reference.json) is baked into the serving image,
so every image tag maps to exactly one model + one training run.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from mlops.drift import build_reference

log = logging.getLogger("train")

FEATURES = [
    "tenure_months",
    "monthly_charges",
    "support_tickets_90d",
    "logins_30d",
    "avg_session_minutes",
    "payment_delays_12m",
    "contract_length_months",
    "feature_adoption_score",
]


def load_data(seed: int, n_samples: int = 20_000) -> tuple[pd.DataFrame, pd.Series]:
    X, y = make_classification(
        n_samples=n_samples,
        n_features=len(FEATURES),
        n_informative=6,
        n_redundant=1,
        weights=[0.8, 0.2],
        class_sep=1.1,
        random_state=seed,
    )
    return pd.DataFrame(X, columns=FEATURES), pd.Series(y, name="churned")


def train(output_dir: Path, seed: int, min_auc: float, min_f1: float, version: str) -> dict:
    X, y = load_data(seed)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=seed
    )
    model = Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "clf",
                GradientBoostingClassifier(
                    n_estimators=200, learning_rate=0.08, max_depth=3, random_state=seed
                ),
            ),
        ]
    )
    model.fit(X_train.to_numpy(), y_train)
    proba = model.predict_proba(X_test.to_numpy())[:, 1]
    metrics = {
        "roc_auc": float(roc_auc_score(y_test, proba)),
        "f1": float(f1_score(y_test, proba >= 0.5)),
        "positive_rate": float(np.mean(y_test)),
    }
    log.info("metrics: %s", metrics)

    _log_to_mlflow(metrics, seed, version)

    if metrics["roc_auc"] < min_auc or metrics["f1"] < min_f1:
        raise SystemExit(
            f"quality gate failed: roc_auc={metrics['roc_auc']:.3f} (min {min_auc}), "
            f"f1={metrics['f1']:.3f} (min {min_f1})"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, output_dir / "model.joblib")
    (output_dir / "reference.json").write_text(
        json.dumps(build_reference(X_train.to_numpy(), FEATURES))
    )
    metadata = {
        "model_version": version,
        "features": FEATURES,
        "metrics": metrics,
        "seed": seed,
        "train_rows": int(len(X_train)),
    }
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))
    log.info("bundle written to %s", output_dir)
    return metadata


def _log_to_mlflow(metrics: dict, seed: int, version: str) -> None:
    """Log to MLflow when a tracking server is configured; training works without it."""
    if not os.getenv("MLFLOW_TRACKING_URI"):
        return
    import mlflow

    mlflow.set_experiment("churn-model")
    with mlflow.start_run(run_name=version):
        mlflow.log_params({"seed": seed, "model": "GradientBoostingClassifier"})
        mlflow.log_metrics(metrics)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("model"))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--min-auc", type=float, default=0.85)
    p.add_argument("--min-f1", type=float, default=0.60)
    p.add_argument("--version", default=os.getenv("CI_COMMIT_SHORT_SHA", "local"))
    a = p.parse_args()
    train(a.output, a.seed, a.min_auc, a.min_f1, a.version)


if __name__ == "__main__":
    sys.exit(main())
