.PHONY: install dev test integration lint format typecheck check migrate migration docker-up docker-down

install:
	uv sync

dev:
	uv run uvicorn app.main:create_app --factory --reload --no-access-log --log-config app/core/logging.json

test:
	uv run pytest

integration:
	@test -n "$$JOB_TRACKER_TEST_DATABASE_URL" || (echo 'Export JOB_TRACKER_TEST_DATABASE_URL for a disposable PostgreSQL database' >&2; exit 1)
	JOB_TRACKER_DATABASE_URL="$$JOB_TRACKER_TEST_DATABASE_URL" uv run alembic upgrade head
	uv run pytest tests/integration

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy

check: lint typecheck test

migrate:
	uv run alembic upgrade head

migration:
	uv run alembic revision --autogenerate -m "$(message)"

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
