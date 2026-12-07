---
name: docker-database-ops
description: "Inspect and operate this project's Docker Compose, PostgreSQL 16, SQLAlchemy, and Alembic stack, with strict safeguards for persistent development data."
---

# Docker Database Operations

Use this skill for local Docker Compose and PostgreSQL operations in the Transaction Ledger and Budgeting API repository. Inspect the current Compose file, Dockerfile, environment configuration, SQLAlchemy settings, and Alembic environment before choosing commands. Do not assume the stack layout is unchanged.

## Project topology observed

- `compose.yaml` defines PostgreSQL 16 as `db`, one-shot `migrate` (`alembic upgrade head`), and FastAPI `api`.
- The normal database is `transaction_ledger` on the named persistent volume `postgres_data`. The API is bound to `127.0.0.1:8000`; `api` waits for healthy `db` and successful `migrate`. The PostgreSQL health check uses `pg_isready`; the API health check calls `/health`.
- The Dockerfile installs root `requirements.txt`, copies `app/` and `alembic/`, runs as a non-root user, and starts Uvicorn.
- SQLAlchemy creates a module-global async engine from `DATABASE_URL`. Alembic chooses `ALEMBIC_DATABASE_URL` when set, otherwise falls back to configured `DATABASE_URL`.
- `tests/conftest.py` requires `TEST_DATABASE_URL` with database name exactly `transaction_ledger_test`, and its fixtures create and drop mapped tables. The app's global engine (including `/health`) is not replaced by the test dependency override.
- `.env.example` shows a local runtime URL to `transaction_ledger`; it does not configure an isolated Compose test stack.

Verify these facts against current files on every task. Never print `.env`, resolved Compose environment values, passwords, tokens, or full credential-bearing connection strings. Redact secrets from command output and logs before sharing.

## Safety rules

- Treat `postgres_data` and any database named `transaction_ledger` as persistent development data unless the user establishes otherwise.
- Never run `docker compose down -v`, remove/prune database volumes, or execute destructive migrations against development data without the user's explicit approval. Do not use volume deletion as a cleanup or troubleshooting shortcut.
- Before any command that starts the migration service or changes database state, inspect the effective target using non-secret metadata and read the pending migration scripts. Compose `up` can start `migrate` automatically; building an image alone does not apply migrations, but starting the stack may.
- Do not run SQL that deletes, truncates, resets, or overwrites data unless it is explicitly approved and the exact target is verified. For diagnostics, prefer read-only connection and catalog queries.
- Do not assume a database is isolated because its URL variable is named `TEST_DATABASE_URL`. Verify host, port, database name, Compose project, and volume identity, and account for every connection path including the app's global engine and Alembic's URL selection.
- If the target, Compose project, volume, or migration impact is ambiguous, stop before state-changing operations and ask for the missing target/approval. Continue with read-only inspection where possible.

## Operational workflow

1. **Inspect configuration:** read `compose.yaml`, `Dockerfile`, `.dockerignore`, `app/core/config.py`, `app/db/session.py`, `alembic/env.py`, and relevant migration files. Use a quiet config validation mode where available; avoid dumping interpolated secrets.
2. **Inspect containers:** use Compose project-scoped `ps`/service status and image listing. Use `docker inspect` only for specific non-secret fields; avoid environment dumps. Establish whether services are running, exited, restarting, or unhealthy before changing anything.
3. **Read logs:** request bounded, service-scoped log tails with timestamps. Inspect `db`, `migrate`, and `api` separately, correlate migration completion with API startup, and redact credentials or financial/user data before reporting.
4. **Build/rebuild:** distinguish image build from service recreation and database migration. Build only the needed service(s) when possible. Before `up` or recreation, state which services will change and check whether the `migrate` dependency will run. Preserve persistent volumes during ordinary rebuild workflows.
5. **Verify health:** check `db` health/`pg_isready`, migration service exit status, API health status, and HTTP `/health`. The app's `/health` also queries PostgreSQL, so use it as a connection-path check only after confirming the runtime database target is appropriate.
6. **Verify connectivity:** use `psql` from the DB container or a minimal SQLAlchemy async connection check against the intended URL. Confirm server/database identity with read-only queries such as server version, `current_database()`, and `current_user`; do not output credentials. Dispose async engines after diagnostics.
7. **Troubleshoot migrations:** compare Alembic current revision with script heads; inspect migration revision/parent and operations; check DB reachability and migration service logs. Distinguish a stale revision, failed migration, schema drift, and application startup failure. Do not blindly downgrade, stamp, autogenerate-and-apply, or rerun a partially applied/destructive migration. Propose a repair and obtain approval when it can affect data or schema.

## Safe test database setup

Use an isolated disposable PostgreSQL instance/Compose project with a separate named volume and test-only credentials. Do not point tests at the normal Compose project or reuse `postgres_data`. Configure `TEST_DATABASE_URL` for the dedicated `transaction_ledger_test` database, and configure runtime `DATABASE_URL` to the same isolated test instance whenever code under test can use the global application engine (notably `/health`). Configure `ALEMBIC_DATABASE_URL` explicitly for any migration operation so it cannot silently fall back to development `DATABASE_URL`.

Before running DB-backed tests, verify all three URLs and the selected Compose project/volume without exposing secrets. The fixture performs `create_all` and `drop_all`; those operations are safe only against a disposable, isolated test database. Do not set up or run destructive test cleanup against the development database. If a separate test stack or credentials are not present, document the missing isolation and stop before running tests or creating database state.

## Reporting

State the Compose project and services inspected, exact non-secret health/connectivity results, migration revision state, any commands that changed containers or schema, and logs/artifact locations. Clearly separate read-only checks from state-changing actions. Report unresolved target ambiguity and request explicit approval before the protected destructive operations above.
