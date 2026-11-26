# Interview rounds and application discovery

Use the authenticated factory and setup in [Job creation](JOB_CREATION.md). Apply Alembic head before serving traffic. Every operation below requires a bearer token and scopes results to that identity.

- `GET /api/v1/jobs?q=backend&company=Acme&status=Interview`: `q` is a case-insensitive literal substring of name, company, or role. `company` is a case-insensitive exact match, and `status` is an exact enum value. Supplied filters combine with AND. `GET /api/v1/jobs/{id}` reads one job. Legacy rows may have null company and role.
- `POST /api/v1/tracking-job-applications` with `{"job_id":"<job UUID>","name":"Technical panel"}` records a named interview round and returns 201 with its ID, job ID, name, and timestamps. It does not change job status. A missing or foreign job returns the same 404. Each successful POST creates a separate round; retrying after an ambiguous response may create a duplicate.
- `GET /api/v1/tracking-job-applications` lists rounds; optional `job_id` narrows results. `GET /api/v1/tracking-job-applications/{id}` reads one round.
- `GET /api/v1/specified-status-progressions` and `GET /api/v1/specified-status-progressions/{id}` read owned progression records. Legacy standalone records have null job ID and status.

Lists return JSON arrays ordered by ascending UUID. Supply `limit` (default 50, maximum 100); if `X-Next-Cursor` is present, pass its value as `after` with the same filters. Pages are not a snapshot across requests. Substring search uses bound parameters and escapes wildcard characters. The owner index narrows the scan; measure per-owner search latency before introducing a trigram index or additional infrastructure.

Run the focused unit and PostgreSQL-backed HTTP tests with `uv run --with-requirements app/infrastructure/requirements.txt --with 'email-validator>=2,<3' pytest tests/unit/test_discovery.py tests/integration/test_discovery_api.py`. Set `JOB_TRACKER_TEST_DATABASE_URL` to a migrated disposable database for the HTTP test; it writes test records.
