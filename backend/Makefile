.PHONY: install dev test format check

install:
	uv export --locked --no-hashes -q | uv pip install --python "$$(which python)" -r -
dev:
	python app.py
test:
	python -m pytest
format:
	python -m ruff format .
	python -m ruff check --fix .
check:
	python -m ruff format --check .
	python -m ruff check .
	python -m mypy
	python -m pytest
