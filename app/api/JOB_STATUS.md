# Salary and status progression

Use the authenticated API factory and setup documented in [Job creation](JOB_CREATION.md). Apply Alembic head before deploying this slice. Existing jobs start at `Applied` with an unknown (`null`) salary. Existing standalone progression records are retained without a job link.

`POST /api/v1/jobs` accepts an optional `salary`, for example `{"company":"Acme","role":"Engineer","salary":"123456.70"}`. Use a decimal string to preserve precision when sending monetary values. The amount is nonnegative with at most two fractional digits; omitted or null means unknown. The API does not infer a currency or pay period. The 201 response includes the salary as a decimal string (or null) and the initial `status`, `Applied`.

With the same bearer token, `POST /api/v1/specified-status-progressions` with `{"job_id":"<job UUID>","status":"Interview"}` records a transition and returns 201 with its ID, job ID, status, name, and timestamps. The name is the resulting status. Continue with `Offer` and then `Rejected`. Skips, reversals, repeats, and transitions out of `Rejected` return `409 INVALID_STATE`. Missing jobs and jobs owned by another user both return 404. Clients that lose a successful response may receive 409 when retrying the same transition; this operation does not create duplicate events.

The use case holds an owner-scoped PostgreSQL row lock from validation through commit. The current status and its progression record are written in one transaction. No queue, cache, or external service is involved.

Run the unit and database-backed HTTP checks with `uv run --with-requirements app/infrastructure/requirements.txt --with 'email-validator>=2,<3' pytest tests/unit/test_job_status.py tests/integration/test_job_status_api.py`. Set `JOB_TRACKER_TEST_DATABASE_URL` to a disposable PostgreSQL database migrated to head to enable the HTTP test, which writes test records.
