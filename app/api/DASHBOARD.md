# Application dashboard

Use the authenticated API factory and database setup in [Job creation](JOB_CREATION.md). Call `GET /api/v1/dashboard` with `Authorization: Bearer <access_token>`.

```json
{"total": 4, "applied": 2, "interview": 1, "offer": 1, "rejected": 0}
```

Each application owned by the authenticated user contributes to exactly one bucket, based on its current status. Progression history and interview rounds are not counted as applications. All four buckets are always present, including when the user has no applications. The total is the sum of the buckets. The fixed-size response is not paginated and must not be cached. Missing or invalid credentials return `401` using the standard error envelope.

PostgreSQL computes the counts in one owner-scoped grouped query, so buckets reflect the same statement snapshot. The existing `ix_jobs_owner_status_id` index supports this query; no new schema or migration is required. Exact counts still scale with the number of applications owned by the caller. Measure query latency before considering precomputed counts or caching.

Run `uv run --with-requirements app/infrastructure/requirements.txt --with 'email-validator>=2,<3' pytest tests/unit/test_dashboard.py tests/integration/test_dashboard_api.py`. Set `JOB_TRACKER_TEST_DATABASE_URL` to a migrated disposable PostgreSQL database to run the test that creates applications and verifies counts and owner isolation.
