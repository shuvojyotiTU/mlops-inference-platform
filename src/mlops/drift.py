"""Population Stability Index (PSI) based feature drift detection."""

from __future__ import annotations

import numpy as np

EPSILON = 1e-4
N_BINS = 10


def build_reference(X: np.ndarray, feature_names: list[str]) -> dict:
    """Capture decile edges and bin fractions per feature from the training set."""
    reference: dict[str, dict[str, list[float]]] = {}
    for i, name in enumerate(feature_names):
        col = X[:, i]
        edges = np.unique(np.quantile(col, np.linspace(0, 1, N_BINS + 1)[1:-1]))
        fractions = _fractions(col, edges)
        reference[name] = {"edges": edges.tolist(), "fractions": fractions.tolist()}
    return reference


def _fractions(values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    bounds = np.concatenate(([-np.inf], edges, [np.inf]))
    counts, _ = np.histogram(values, bins=bounds)
    return counts / max(len(values), 1)


def psi(reference_fractions: np.ndarray, current_fractions: np.ndarray) -> float:
    ref = np.clip(reference_fractions, EPSILON, None)
    cur = np.clip(current_fractions, EPSILON, None)
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def feature_psi(reference: dict, feature: str, values: np.ndarray) -> float:
    ref = reference[feature]
    edges = np.asarray(ref["edges"])
    return psi(np.asarray(ref["fractions"]), _fractions(values, edges))


def drift_report(reference: dict, feature_names: list[str], window: np.ndarray) -> dict[str, float]:
    """PSI per feature. Rule of thumb: <0.1 stable, 0.1-0.25 moderate, >0.25 major drift."""
    return {
        name: feature_psi(reference, name, window[:, i]) for i, name in enumerate(feature_names)
    }
