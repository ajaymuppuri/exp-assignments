.PHONY: install run run-app test

PORT ?= 8001
EXPERIMENTS_FILE ?= experiments.yaml
APP_PORT ?= 8002
ASSIGNMENT_URL ?= http://localhost:8001
EVENTS_DIR ?= data/landing
FLUSH_SECONDS ?= 5

install:
	uv sync --frozen

run:
	EXPERIMENTS_FILE=$(EXPERIMENTS_FILE) uv run --frozen uvicorn assignments.app:app --port $(PORT)

run-app:
	ASSIGNMENT_URL=$(ASSIGNMENT_URL) EVENTS_DIR=$(EVENTS_DIR) FLUSH_SECONDS=$(FLUSH_SECONDS) uv run --frozen uvicorn app.main:app --port $(APP_PORT)

test:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest
