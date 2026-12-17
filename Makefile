.PHONY: install run test

PORT ?= 8001
EXPERIMENTS_FILE ?= experiments.yaml

install:
	uv sync --frozen

run:
	EXPERIMENTS_FILE=$(EXPERIMENTS_FILE) uv run --frozen uvicorn assignments.app:app --port $(PORT)

test:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest
