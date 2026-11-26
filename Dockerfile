# syntax=docker/dockerfile:1.7
ARG PYTHON_IMAGE=python:3.13-slim-bookworm
FROM ghcr.io/astral-sh/uv:0.9.13 AS uv
FROM ${PYTHON_IMAGE} AS dependencies
WORKDIR /srv/job-tracker
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock* ./
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_LINK_MODE=copy sh -ec 'if [ ! -f uv.lock ]; then uv lock; fi; uv sync --locked --no-dev'

FROM ${PYTHON_IMAGE} AS runtime
ENV PATH="/srv/job-tracker/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    JOB_TRACKER_ENVIRONMENT=production
WORKDIR /srv/job-tracker
RUN groupadd --gid 10001 jobtracker && useradd --uid 10001 --gid 10001 --no-create-home jobtracker
COPY --from=dependencies /srv/job-tracker/.venv ./.venv
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2).close()"]
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "app/core/logging.json", "--timeout-graceful-shutdown", "20"]
