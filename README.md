# Job Tracker

Track job applications, interview rounds, and status, then search your applications and view your dashboard. The FastAPI service stores data in PostgreSQL and scopes access to the authenticated account.

## Local development

Install Python 3.13, [uv](https://docs.astral.sh/uv/), GNU Make, OpenSSL, and PostgreSQL (or Docker with Compose). Copy `.env.example` to `.env`, set an async PostgreSQL URL for a database you control, and generate a signing key with `openssl rand -hex 32`. Do not commit `.env`.

```sh
uv python install 3.13
make install
make migrate
make dev
```

Visit `http://localhost:8000/docs`. OpenAPI and interactive docs are available only in development and testing. Both `app.main:create_app` and `app.api.factory:create_app` resolve to the authenticated factory. There is no liveness-only deployment entry point.

### Configuration

Environment overrides `.env`. Launch host commands from the repository root.

| Variable | Purpose |
| --- | --- |
| `JOB_TRACKER_ENVIRONMENT` | `development` (default), `testing`, `staging`, or `production`. |
| `JOB_TRACKER_DATABASE_URL` | Required async URL: `postgresql+asyncpg://USER:PASSWORD@HOST:5432/DB`. Percent-encode special characters in credentials. |
| `JOB_TRACKER_TOKEN_SIGNING_KEY` | Required for the API, not migrations. A 32-byte random key encoded as 64 hex characters. Share across replicas; rotation invalidates existing tokens. |
| `JOB_TRACKER_DATABASE_POOL_SIZE` | Persistent connections per process; defaults to 5. |
| `JOB_TRACKER_DATABASE_MAX_OVERFLOW` | Additional connections per process; defaults to 5. |
| `JOB_TRACKER_DATABASE_TIMEOUT_SECONDS` | Connection, pool checkout, and driver command timeout; defaults to 5 seconds. |
| `JOB_TRACKER_READINESS_TIMEOUT_SECONDS` | Probe deadline; defaults to 2 seconds. |
| `JOB_TRACKER_OTLP_TRACES_ENDPOINT` | Optional full OTLP/HTTP trace endpoint, including `/v1/traces`. |
| `JOB_TRACKER_TEST_DATABASE_URL` | Disposable PostgreSQL database for tests; not a runtime setting. |
| `POSTGRES_PASSWORD`, `JOB_TRACKER_COMPOSE_DATABASE_URL` | Compose-only local settings. Use `db` as the host in the Compose URL. |

### API workflow

1. `POST /api/v1/auth/register` with `{"email":"person@example.com","password":"a-long-unique-password"}`. Log in at `POST /api/v1/auth/login` with the same body. Send the returned token as `Authorization: Bearer <access_token>` on the following requests.
2. `POST /api/v1/jobs` with `{"company":"Acme","role":"Engineer","salary":"120000.00"}`. The response is 201 and starts at `Applied`. Salary is an optional decimal with no inferred currency or pay period.
3. `POST /api/v1/specifIed-status-progressions` (use the lowercase path `/api/v1/specified-status-progressions`) with `{"job_id":"<job UUID>","status":"Interview"}`. Then advance to `Offer`, then `Rejected`. Skips, repetitions, and reversals conflict.
4. `POST /api/v1/tracking-job-applications` with `{"job_id":"<job UUID>","name":"Technical panel"}` to record an interview round without changing status.
5. `GET /api/v1/jobs?q=engineer&company=Acme&status=Interview` combines filters. Lists accept `limit` and an exclusive `after` cursor from `X-Next-Cursor`. `GET /api/v1/dashboard` returns a total and current-status counts.

Failures use `{"error":{"code":"RESOURCE_NOT_FOUND","message":"The resource was not found.","details":{}},"request_id":"…"}`. The HTTP platform translates domain, application, validation, and unexpected failures at the boundary. Foreign-owned resources are indistinguishable from absent resources; internal exception values are not returned to callers.

## Checks and migrations

```sh
make check
export JOB_TRACKER_TEST_DATABASE_URL='postgresql+asyncpg://USER:PASSWORD@localhost:5432/jobtracker_test'
make integration
uv run pre-commit install
```

Tests use pytest and pytest-asyncio. Database-backed cases require a migrated disposable database; CI provisions one, exercises migration downgrade/upgrade, audits runtime dependencies, and smoke-tests the image. Use `make migration message='describe schema change'` to generate a revision, then review the SQL and both migration directions. Apply upgrades once before rolling out API replicas; do not run migrations at API startup.

## Docker and deployment

For Compose, set `POSTGRES_PASSWORD`, `JOB_TRACKER_TOKEN_SIGNING_KEY`, and `JOB_TRACKER_COMPOSE_DATABASE_URL` in `.env`. The URL uses user and database `jobtracker` and host `db`. Run `make docker-up`; the one-shot migration service runs before the API. `make docker-down` preserves the database volume. Do not use this local Compose setup as a public deployment.

For production, build from a reviewed dependency lock, run `alembic upgrade head` as a one-shot job using the image, and inject runtime settings through the deployment secret manager. This delivery task cannot write `uv.lock`; `uv lock` is needed if the checkout lacks a compatible lock. Review and commit the generated lock in a dependency rollout. Until then a fresh resolution is not reproducible across builds. Pin production Python and PostgreSQL image digests in the release configuration.

Use one Uvicorn process per container, terminate TLS at a trusted ingress, restrict metrics access, and configure request-size limits and rate limits on registration and login. Use trusted proxy settings only. Budget PostgreSQL connections across all replicas and allow enough termination time for graceful request completion and telemetry shutdown. See [Architecture and operations](docs/architecture.md).

### Troubleshooting

- `/health/live` succeeds but `/health/ready` fails: verify PostgreSQL reachability, credentials, TLS settings, and connection capacity. Readiness does not verify the schema revision; check `uv run alembic current` separately.
- The API refuses to start: verify the full database URL and the signing key length without printing secrets.
- `/docs` returns 404: verify the environment. This is intentional in staging and production.
- Compose cannot bind port 5432 or 8000: stop the conflicting process or change the host-side port mapping.
