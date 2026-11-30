UV ?= uv
HOST ?= 127.0.0.1
PORT ?= 8002

.DEFAULT_GOAL := help
.PHONY: help check-uv install mongo-up mongo-down mongo-logs run test

help:
	@echo "Iqana v2"
	@echo "  make install       Install Python dependencies"
	@echo "  make mongo-up      Start the local MongoDB container"
	@echo "  make mongo-down    Stop MongoDB (keeps its data volume)"
	@echo "  make mongo-logs    Tail MongoDB logs"
	@echo "  make run           Start the API and report page"
	@echo "  make test          Run the unit and integration tests (starts MongoDB)"
	@echo ""
	@echo "Options: PORT=8003 HOST=0.0.0.0"

check-uv:
	@command -v $(UV) >/dev/null 2>&1 || { echo "uv is required. Install it from https://docs.astral.sh/uv/" >&2; exit 1; }

install: check-uv
	$(UV) sync

mongo-up:
	docker compose up -d --wait mongo

mongo-down:
	docker compose stop mongo

mongo-logs:
	docker compose logs -f mongo

run: check-uv mongo-up
	@if test -f .env; then \
		env -u VIRTUAL_ENV $(UV) run --env-file .env uvicorn app:app --host $(HOST) --port $(PORT); \
	else \
		env -u VIRTUAL_ENV $(UV) run uvicorn app:app --host $(HOST) --port $(PORT); \
	fi

test: check-uv mongo-up
	$(UV) run python -m unittest discover -s tests -v
