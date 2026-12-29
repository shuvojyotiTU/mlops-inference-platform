import pytest

from mlops.train import train


@pytest.fixture(scope="session")
def bundle(tmp_path_factory):
    out = tmp_path_factory.mktemp("model")
    train(out, seed=7, min_auc=0.80, min_f1=0.50, version="test")
    return out
