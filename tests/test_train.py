import json

import pytest

from mlops.train import train


def test_bundle_contents(bundle):
    meta = json.loads((bundle / "metadata.json").read_text())
    assert meta["model_version"] == "test"
    assert meta["metrics"]["roc_auc"] > 0.80
    assert (bundle / "model.joblib").exists()
    assert (bundle / "reference.json").exists()


def test_quality_gate_blocks_bad_model(tmp_path):
    with pytest.raises(SystemExit, match="quality gate failed"):
        train(tmp_path, seed=7, min_auc=0.999, min_f1=0.999, version="bad")
    assert not (tmp_path / "model.joblib").exists()
