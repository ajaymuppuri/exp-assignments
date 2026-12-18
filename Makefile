.PHONY: install run run-app simulate test

PORT ?= 8001
EXPERIMENTS_FILE ?= experiments.yaml
APP_PORT ?= 8002
ASSIGNMENT_URL ?= http://localhost:8001
APP_URL ?= http://localhost:8002
EVENTS_DIR ?= data/landing
FLUSH_SECONDS ?= 5
VISITORS ?= 1000
SEED ?= 42

install:
	uv sync --frozen

run:
	EXPERIMENTS_FILE=$(EXPERIMENTS_FILE) uv run --frozen uvicorn assignments.app:app --port $(PORT)

run-app:
	ASSIGNMENT_URL=$(ASSIGNMENT_URL) EVENTS_DIR=$(EVENTS_DIR) FLUSH_SECONDS=$(FLUSH_SECONDS) uv run --frozen uvicorn app.main:app --port $(APP_PORT)

simulate:
	uv run --frozen python -m scripts.simulate --visitors $(VISITORS) --seed $(SEED) --app-url $(APP_URL)

test:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest
