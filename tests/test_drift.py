import numpy as np

from mlops.drift import build_reference, drift_report


def test_no_drift_on_same_distribution():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(5000, 2))
    ref = build_reference(X, ["a", "b"])
    report = drift_report(ref, ["a", "b"], rng.normal(size=(2000, 2)))
    assert all(v < 0.1 for v in report.values())


def test_detects_shifted_feature():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(5000, 2))
    ref = build_reference(X, ["a", "b"])
    shifted = rng.normal(size=(2000, 2))
    shifted[:, 1] += 2.0
    report = drift_report(ref, ["a", "b"], shifted)
    assert report["a"] < 0.1
    assert report["b"] > 0.25
