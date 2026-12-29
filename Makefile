.PHONY: install lint test train run docker kustomize
export PYTHONPATH := src

install:
	pip install -r requirements-dev.txt

lint:
	ruff check src tests && ruff format --check src tests

test:
	pytest -q

train:
	python -m mlops.train --output model --version local

run: train
	MODEL_DIR=model uvicorn mlops.serving:app_factory --factory --port 8080

docker: train
	docker build -t churn-inference:local .

kustomize:
	kustomize build deploy/overlays/staging
	kustomize build deploy/overlays/prod
