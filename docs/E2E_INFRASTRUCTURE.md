# E2E Infrastructure

This setup is separate from the development and pytest database stacks. It uses Compose project `transaction-ledger-e2e`, PostgreSQL database `transaction_ledger_e2e`, and volume `transaction_ledger_e2e_postgres_data`.

Do not use the regular `docker/compose.yaml` for E2E. Its migration service targets the development database and its PostgreSQL data is stored in `postgres_data`.

## Environment

Create `.env.e2e` from the example only if it does not already exist. On first creation, replace both placeholder values with distinct, E2E-only 64-character hexadecimal secrets:

- `E2E_POSTGRES_PASSWORD`: password for the dedicated `ledger_e2e` PostgreSQL user.
- `E2E_SECRET_KEY`: separate JWT signing key for the E2E API.

`.env.e2e` is ignored by Git. Do not copy credentials from `.env` or reuse development, unit-test, benchmark, or production secrets. The Compose file constructs `DATABASE_URL` and `ALEMBIC_DATABASE_URL` itself; do not override them. Both target `e2e-db:5432/transaction_ledger_e2e` with the dedicated user.

## Validate and start only the E2E stack

Run these commands from the repository root in PowerShell:

```powershell
if (-not (Test-Path .env.e2e)) {
    Copy-Item .env.e2e.example .env.e2e
    # First-time setup only: edit .env.e2e and replace both placeholder secrets before continuing.
} else {
    Write-Host ".env.e2e already exists; preserving its configured credentials."
}

docker compose --env-file .env.e2e -f docker/compose.e2e.yaml config --quiet
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml up -d --build --wait e2e-api
```

The database service publishes `127.0.0.1:55433` only for local verification. The API is published at `127.0.0.1:8001`. The API container connects to `e2e-db:5432` on the E2E-only Compose network.

The `e2e-preflight` service must complete successfully before PostgreSQL is started, so placeholder secrets cannot initialize the E2E volume. The migration and API commands repeat `e2e_preflight.py` before invoking Alembic or Uvicorn. The preflight imports only Python standard-library modules. It fails closed unless both URLs use the exact E2E host, internal port, database, and dedicated user; the URLs must match and use the E2E password. It also requires a separate E2E JWT key. It never prints credentials or connects to PostgreSQL.

## Verify the database target and API

Verify URL targets from inside the E2E API container without printing the URLs:

```powershell
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml exec e2e-api python /app/e2e_preflight.py
```

Verify the database identity with a read-only query:

```powershell
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml exec e2e-db psql -U ledger_e2e -d transaction_ledger_e2e -Atc "SELECT current_database();"
```

The expected output is `transaction_ledger_e2e`. Check API health:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

The response should report a healthy API with a connected database.

## Stop the E2E services

Stop only the E2E services. This preserves the E2E named volume and all E2E database contents:

```powershell
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml stop e2e-api e2e-migrate e2e-db
```

Never use `docker compose down -v`, volume prune/remove commands, or the development Compose project as E2E cleanup.
This infrastructure phase does not reset or delete database records; E2E data remains in the named volume after stopping services.

## Troubleshooting

- **Missing environment variables:** verify `.env.e2e` exists and both values are non-empty 64-character hexadecimal strings. Do not substitute `.env`.
- **Preflight reports a malformed URL or target mismatch:** do not bypass the preflight. Confirm the E2E Compose environment still points to `e2e-db:5432/transaction_ledger_e2e` and both URLs use the same dedicated credential.
- **Port binding fails:** check whether host port `8001` or `55433` is already occupied. The database URL inside the containers remains `e2e-db:5432`; do not change it to the development or unit-test target.
- **Migration service exits before Alembic starts:** inspect its scoped logs. The preflight runs first, so a target or secret failure should be corrected in `.env.e2e`; never remove the guard.
- **API does not become healthy:** verify `e2e-db` health and the completed `e2e-migrate` service in this Compose project. The regular `api` and `migrate` services are not part of this stack.
