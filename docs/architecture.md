# Architecture and operations

## Dependency boundaries

`app/main.py` exposes the ASGI factory. `app/api/factory.py` wires identity, job writing, progression, discovery, dashboard, and platform capabilities. Routes validate HTTP input and serialize DTOs. `app/application/` defines use cases and ports; `app/domain/` owns values, status invariants, and transport-independent errors. Concrete implementations live in `app/infrastructure/`. ORM objects do not cross into response models. `app/core/` and `app/middleware/` hold settings, telemetry, and the HTTP error boundary. Alembic records the schema history, and `tests/` contains unit, API, and PostgreSQL integration checks.

## Data and concurrency

The trusted bearer subject scopes every business lookup or write. An application is owned by a user. Progression records and interview rounds reference the application. The relational database is the source of truth; no Redis, worker, cache, or external application client is justified. Status updates lock the owned application row and commit the new status and its progression record together. A competing identical transition receives a conflict rather than adding a second event. Interview POST is not idempotent; do not blindly retry an ambiguous success. Foreign-owned IDs return the same not-found response as missing IDs.

List queries bound result size using UUID keyset pagination; pages are not cross-request snapshots. Dashboard aggregates current status in one grouped statement. The owner/status index helps bound the scan to relevant rows, but exact counts still grow with account size. Substring search escapes wildcard characters and can scan the owner's rows; measure latency before adding a trigram index or a derived read model.

## Signals and incident triage

Use `/health/live` for process restart decisions and `/health/ready` for traffic admission. Readiness checks a bounded database round trip, not a migration revision. Scrape `/metrics` separately for each replica. `job_tracker_http_request_duration_seconds` provides request latency by method, route pattern, and status. Configure OTLP HTTP export to send traces to a collector; use request IDs to correlate events. The `job_tracker.events` logger emits JSON to stdout with the supplied logging configuration. Server lifecycle messages go to stderr. HTTP access logging is disabled in the production command to avoid recording raw URLs and duplicating structured request events.

Route error events to the operational log backend for alerting; do not attach credentials, request bodies, or SQL parameters. For slow database-backed routes, correlate route latency with PostgreSQL-side query statistics, connection saturation, and lock waits. Enable `pg_stat_statements` through the managed database when available and restrict access to its output. Avoid exporting query binds or raw request search terms. No separate external error tracking client is required to use the structured error events.

Production review focus: owner scoping, transactional transitions, bounded password work and database waits, pool budgeting, schema rollout, telemetry disposal, and handling of ambiguous retries. The CI checks and integration suite are the verification gates; the absence of a checked-in compatible lock is a release reproducibility risk, not a reason to bypass dependency auditing.
