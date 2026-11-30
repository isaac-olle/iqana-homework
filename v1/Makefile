# Single interface of the project: everything runs through `make`.
# The environment (.venv) is created and maintained by `uv` automatically.

DATA_DIR := Iqana_Software_Engineer_Take-Home/data
ENV_FILE ?= .env
UV_RUN := uv run --env-file $(ENV_FILE)

BTC_FUTURES_FILE := $(DATA_DIR)/binance_futures_close_price_1h_rest_20260116_1234.csv
GLASSNODE_FILE   := $(DATA_DIR)/btc_glassnode_metrics.csv

RUN = PYTHONPATH=src $(UV_RUN) python -m iqana analyze

.DEFAULT_GOAL := help
.PHONY: help check-uv setup test btc-futures glassnode run api frontend-install frontend

help:
	@echo "Usage:"
	@echo "  make setup                Create the .venv environment and install the dependencies"
	@echo "  make test                 Run the tests"
	@echo "  make btc-futures          Run the workflow with the Binance futures prices"
	@echo "  make glassnode            Run the workflow with the Glassnode metrics"
	@echo "  make run DATA=<file>      Run the workflow with any CSV file"
	@echo "  make api                 Start the FastAPI backend on port 8000"
	@echo "  make frontend-install    Install the frontend dependencies"
	@echo "  make frontend            Start the React frontend on port 5173"

check-uv:
	@command -v uv >/dev/null 2>&1 || { echo "error: uv must be installed (https://docs.astral.sh/uv/)" >&2; exit 1; }

setup: check-uv
	uv sync

test: check-uv
	$(UV_RUN) pytest

btc-futures: check-uv
	$(RUN) "$(BTC_FUTURES_FILE)"

glassnode: check-uv
	$(RUN) "$(GLASSNODE_FILE)"

run: check-uv
	@test -n "$(DATA)" || (echo "error: specify the file, e.g. make run DATA=<file.csv>" >&2; exit 2)
	$(RUN) "$(DATA)"

api: check-uv
	PYTHONPATH=src $(UV_RUN) uvicorn iqana.api:app --reload --port 8000

frontend-install:
	cd frontend && npm install

frontend:
	cd frontend && npm run dev
