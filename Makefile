.PHONY: install test

install:
	uv sync --frozen

test:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest
