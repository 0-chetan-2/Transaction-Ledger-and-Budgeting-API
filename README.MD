# Transaction Ledger and Budgeting API

A full-stack personal finance application for managing a financial transaction ledger, monthly budgets, and financial analytics. It combines a React and TypeScript frontend with an asynchronous FastAPI API, JWT authentication, PostgreSQL `NUMERIC` monetary storage, duplicate-aware CSV ingestion, IST-aware reporting, and automated backend, component, and browser testing.

## Project overview

Bank statement records, manually entered transactions, and monthly spending plans are often spread across separate tools. This project brings those records into one user-scoped ledger and provides budget tracking and reporting over the same transaction data.

The API exposes authentication, transaction, CSV import, budget, analytics, and health endpoints. The frontend provides login and registration, a dashboard, transaction and CSV workflows, budgets, and analytics.

## Problem statement and objectives

The project aims to:

- Keep income and expense records in a searchable, user-isolated ledger.
- Import the supported Union Bank CSV layout and detect duplicate rows.
- Track monthly category budgets against matching expenses.
- Summarize income, expenses, balances, and expense categories.
- Preserve monetary precision with Python `Decimal` and PostgreSQL `NUMERIC`.
- Apply Asia/Kolkata (IST) calendar boundaries to financial reporting.
- Make schema changes explicit and repeatable with Alembic.
- Verify behavior with backend, frontend component, utility, and browser tests.

## Key features

- User registration and login using JWT bearer tokens; passwords are hashed with Argon2.
- User-scoped transaction CRUD, pagination, category/type/date filters, and sorting.
- CSV upload for the supported Union Bank statement headers, row-level validation, and duplicate reporting.
- Monthly budgets unique per user, category, month, and year.
- Frontend spending progress calculated from expense transactions matching the budget category and IST month.
- Lifetime summary, monthly income/expense/balance analytics, and monthly expense totals by category.
- Decimal/Numeric financial amounts and timezone-aware transaction timestamps.
- Isolated test-database protections and a separate E2E Compose stack.
- Health endpoint at `/health`; interactive API documentation at `/docs`.

## Architecture

The React application calls the FastAPI endpoints over HTTP. Protected API routes resolve the bearer token to a user and use an injected asynchronous SQLAlchemy session. CSV parsing/deduplication and analytics aggregation have service modules; transaction and budget CRUD logic currently lives in their routers.

```mermaid
flowchart LR
    Browser["React 19 + TypeScript<br/>Vite, React Router, Recharts"]
    API["FastAPI application"]
    Auth["JWT auth routes<br/>Auth dependency / ownership"]
    Tx["Transaction routes"]
    Csv["CSV service<br/>parse, validate, fingerprint"]
    Bud["Budget routes"]
    Analytics["Analytics routes"]
    AnalyticsSvc["Analytics service"]
    DBSession["SQLAlchemy 2 async<br/>session dependency"]
    PG[("PostgreSQL 16")]
    Alembic["Alembic migrations"]

    Browser -->|"HTTP / JSON + bearer token"| API
    API --> Auth
    API --> Tx
    API --> Bud
    API --> Analytics
    Tx --> Csv
    Analytics --> AnalyticsSvc
    Auth --> DBSession
    Tx --> DBSession
    Bud --> DBSession
    AnalyticsSvc --> DBSession
    DBSession --> PG
    Alembic -->|"versioned schema changes"| PG
```

The regular Docker Compose stack runs PostgreSQL, a one-shot migration service, and the API. The frontend is started separately with Vite. The E2E Compose stack is separate and uses its own database, volume, preflight, migration service, and API.

## Technology stack

| Area | Technologies |
| --- | --- |
| Backend | Python 3.12 image, FastAPI, Pydantic v2, SQLAlchemy 2 async |
| Database | PostgreSQL 16, asyncpg |
| Schema migrations | Alembic |
| Authentication | JWT (configured algorithm, default HS256), Argon2 password hashing |
| Frontend | React 19, TypeScript, Vite, React Router, Tailwind CSS v4 |
| Charts | Recharts |
| Backend tests | Pytest, pytest-asyncio, pytest-cov |
| Frontend tests | Vitest, React Testing Library, jest-dom, jsdom |
| Browser tests | Playwright Test with Chromium |
| Local orchestration | Docker Compose |

## Project directory structure

```text
.
├── app/
│   ├── core/                 # Settings, JWT/password security, auth dependency
│   ├── db/                   # SQLAlchemy base, async engine and session dependency
│   ├── models/               # User, transaction and budget ORM models
│   ├── routers/              # Auth, transactions, budgets and analytics endpoints
│   ├── schemas/              # Pydantic request and response models
│   ├── services/             # CSV import and analytics logic
│   └── main.py               # FastAPI app, CORS, health check and router setup
├── alembic/
│   ├── env.py                # Async migration environment and URL selection
│   └── versions/             # Initial schema and transaction indexes
├── tests/                    # Backend API, service, isolation and failure tests
├── frontend/
│   ├── src/
│   │   ├── api/              # Axios API clients
│   │   ├── components/       # Protected route, layout and CSV modal
│   │   ├── context/          # Authentication context
│   │   ├── pages/            # Login, register, dashboard, transactions, budgets, analytics
│   │   ├── types/            # TypeScript API types
│   │   └── utils/            # API error and IST calendar utilities
│   ├── tests/                # Vitest component tests and IST utility tests
│   ├── e2e/                  # Playwright smoke and workflow tests
│   ├── playwright.config.ts
│   ├── vitest.config.ts
│   └── package.json
├── docker/
│   ├── Dockerfile            # Development API image
│   ├── Dockerfile.e2e        # E2E API/migration image with preflight
│   ├── compose.yaml          # Development PostgreSQL, migration and API
│   ├── compose.e2e.yaml      # Isolated browser-test stack
│   └── e2e_preflight.py      # Fail-closed E2E database target guard
├── docs/                     # QA audit, E2E infrastructure and benchmark notes
├── scripts/                  # Local benchmark scripts and benchmark Alembic config
├── alembic.ini
├── .env.example              # Non-secret development template
├── .env.e2e.example          # Non-secret E2E template
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
└── README.MD
```

## Database design and relationships

A user owns zero or more transactions and budgets. Both child tables reference `users.id`; transaction and budget queries are scoped to the authenticated user. Email is unique. Budgets have a database uniqueness constraint on `(user_id, category, month, year)`.

| Table | Important columns | Integrity details |
| --- | --- | --- |
| `users` | UUID id, username, unique email, password hash, creation timestamp | Passwords are stored as hashes, never as submitted plaintext. |
| `transactions` | UUID id/user_id, amount, type, category, description, transaction timestamp, merchant, source, external reference | Amount is `NUMERIC(12,2)`; transaction and creation timestamps use timezone-aware PostgreSQL timestamps. |
| `budgets` | UUID id/user_id, category, amount, month, year, creation timestamp | Amount is `NUMERIC(12,2)`; one budget per user/category/month/year. |

The current migrations create the tables and then add composite transaction indexes on `(user_id, transaction_date)` and `(user_id, category)`. Use Alembic to apply schema changes; the application does not create production tables at startup.

The repository also includes local synthetic benchmark notes in `docs/performance-benchmark.md`; they describe the tested environment and limitations and are not production latency or throughput guarantees.

## API endpoint documentation

All paths below are relative to the API origin (for example, `http://localhost:8000`). The API also serves OpenAPI documentation at `/docs`, `/redoc`, and `/openapi.json`.

### Authentication

| Method | Path | Access | Behavior |
| --- | --- | --- | --- |
| POST | `/auth/register` | Public | Creates an account; returns the user representation. Duplicate email returns 409. |
| POST | `/auth/login` | Public | Validates email/password and returns `access_token` and `token_type`. |
| GET | `/auth/me` | Bearer token | Returns the authenticated user. |

### Transactions

| Method | Path | Access | Behavior |
| --- | --- | --- | --- |
| POST | `/transactions/` | Bearer token | Creates a manual transaction. |
| GET | `/transactions/` | Bearer token | Lists the current user's transactions. |
| GET | `/transactions/{transaction_id}` | Bearer token | Retrieves one transaction owned by the current user. |
| PUT | `/transactions/{transaction_id}` | Bearer token | Updates supplied transaction fields. |
| DELETE | `/transactions/{transaction_id}` | Bearer token | Deletes a transaction owned by the current user. |
| POST | `/transactions/import` | Bearer token | Imports a Union Bank CSV file and returns row counts and rejection details. |

The list endpoint supports `page` (default 1), `limit` (default 10, maximum 100), `category`, `transaction_type` (`income` or `expense`), inclusive `start_date` and `end_date`, and `sort_by` (`transaction_date` by default, or `created_at`). Results are ordered descending by the selected sort field, with a deterministic ID tie-breaker.

### Budgets

| Method | Path | Access | Behavior |
| --- | --- | --- | --- |
| POST | `/budgets/` | Bearer token | Creates a monthly category budget; a duplicate user/category/period returns 409. |
| GET | `/budgets/` | Bearer token | Lists the current user's budgets; optional `month` and `year` query filters. |
| GET | `/budgets/{budget_id}` | Bearer token | Retrieves one budget owned by the current user. |
| PUT | `/budgets/{budget_id}` | Bearer token | Updates supplied fields on an owned budget. |
| DELETE | `/budgets/{budget_id}` | Bearer token | Deletes an owned budget. |

The backend budget API stores and returns the budget limit and period. The frontend calculates actual spending from the authenticated user's matching expense transactions; actual spending is not a field in the budget response.

### Analytics and system

| Method | Path | Access | Behavior |
| --- | --- | --- | --- |
| GET | `/analytics/summary` | Bearer token | Lifetime income, expenses, and net balance for the current user. |
| GET | `/analytics/monthly?year={year}` | Bearer token | Monthly income, expenses, and balance for the requested calendar year. |
| GET | `/analytics/categories?month={month}&year={year}` | Bearer token | Expense totals by category for the requested month and year. |
| GET | `/health` | Public | Runs a lightweight database check and reports healthy/connected or HTTP 503. |

Analytics responses use Decimal values serialized by the API. Analytics queries are scoped to the current user.

## Authentication and authorization

Registration accepts a username, email, and password. Passwords are hashed using the configured password-hashing library. Login returns a JWT access token; send it on protected calls as:

```http
Authorization: Bearer <access_token>
```

The API validates the token and resolves its subject to a user. Transaction, budget, and analytics queries use that authenticated user's ID, so a client cannot select another user's records by supplying a user ID in the request. The API currently uses a configured JWT algorithm and expiration; the default algorithm is HS256 and the default token lifetime is 30 minutes.

## CSV import workflow and duplicate detection

The import endpoint accepts the supported Union Bank CSV columns:

`Date`, `Transaction Date`, `Description / Particulars`, `Cheque No`, `Debit (Dr)`, `Credit (Cr)`, `Balance`, and `Branch`.

The transaction date is expected as `YYYY-MM-DD`. Exactly one of debit or credit must contain a positive finite amount, with at most two decimal places and a value below 10,000,000,000. Debit rows become expenses; credit rows become income. Imported rows use category `Uncategorized`, source `csv`, no merchant, and the cheque number as external reference when present. Invalid rows are reported while valid rows can still be imported. Uploads are limited to 5 MB.

```mermaid
flowchart TD
    Upload["Authenticated CSV upload"] --> FileCheck["Check extension, size and UTF-8"]
    FileCheck --> HeaderCheck["Validate required Union Bank headers"]
    HeaderCheck --> RowParse["Parse each row and validate date/amount"]
    RowParse --> Fingerprint["Build date + amount + type + description + reference fingerprint"]
    Fingerprint --> Lock["Acquire transaction-scoped lock for this user"]
    Lock --> Existing["Find candidate records for this user"]
    Existing --> Compare["Compare full fingerprints; also detect within-file duplicates"]
    Compare --> Insert["Insert valid non-duplicates and commit"]
    Compare --> Result["Return inserted, duplicate and rejected counts"]
    Insert --> Result
```

Duplicate identity includes transaction date, amount, type, description, and external reference. Detection is scoped to the importing user; a per-user PostgreSQL advisory lock serializes concurrent import checks. Re-imported duplicates are reported rather than inserted again. This is duplicate-aware CSV ingestion; it does not use a separate client-supplied idempotency key.

## Financial precision and IST timezone conventions

Transaction and budget amounts are Python `Decimal` values stored as PostgreSQL `NUMERIC(12,2)`. The storage range supports up to 10 digits before the decimal point and two fractional digits. Monetary aggregation in the backend retains Decimal/Numeric values; frontend rendering may format those values for display.

Transaction timestamps are timezone-aware instants stored as PostgreSQL `timestamptz`. **Asia/Kolkata (IST, UTC+05:30) is the canonical financial reporting calendar.** Monthly and yearly analytics use IST boundaries and derive calendar month/year in IST. Budget periods are selected as IST months; the frontend queries matching IST-aware transaction boundaries while the transaction API retains its inclusive end-date contract.

## Budget and analytics functionality

Budgets are user-owned monthly limits by category. The page loads the selected month's budgets and expense transactions, then totals expenses whose normalized category matches each budget. Income and transactions outside the selected IST month do not count toward that spending total. Budget creation, editing, duplicate handling, and deletion are exposed through the budget API.

Analytics includes a lifetime summary, monthly aggregates for a selected year, and expense totals grouped by category for a selected month. Monthly balance is income minus expenses. Reports are user-scoped and use IST calendar periods.

## Environment configuration

The application reads settings from environment variables and a root `.env` file. The tracked `.env.example` is a template only. **Do not read secrets from another environment file into documentation, commit real credentials, or use the example placeholder as a signing key.**

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Async SQLAlchemy application connection, normally `postgresql+asyncpg://...`. |
| `ALEMBIC_DATABASE_URL` | Optional migration-only override; Alembic uses it when set, otherwise it uses `DATABASE_URL`. |
| `SECRET_KEY` | Required JWT signing key. Must be at least 32 bytes and must not be a known placeholder. |
| `ALGORITHM` | JWT algorithm; defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime in minutes; defaults to 30. |
| `CORS_ALLOWED_ORIGINS` | Comma-separated exact HTTP(S) origins; defaults to `http://localhost:5173`. |
| `POSTGRES_PASSWORD` | Required by the development Compose file for its PostgreSQL service. |
| `TEST_DATABASE_URL` | Required by backend pytest fixtures; must target database `transaction_ledger_test` on `localhost` or `127.0.0.1`. |
| `BENCHMARK_DATABASE_URL` | Optional dedicated URL used by benchmark tooling. |

Generate a signing secret locally, then place it in your untracked `.env` file:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

This prints a fresh 64-character hexadecimal value in your local terminal. Keep it private. Generate a separate value for the E2E API. The backend does not silently create a signing secret.

For multiple browser origins, configure comma-separated exact origins, such as `https://<frontend-origin>,https://<admin-origin>` using origins you control. Entries are trimmed and validated; paths and wildcard origins are not accepted. Credentials are enabled only with the explicit allowlist. Replace the localhost default in production configuration rather than adding an unrestricted origin.

## Local development setup

### Prerequisites

- Git.
- Python 3.12 (the Docker images use Python 3.12).
- Node.js and npm compatible with the frontend toolchain.
- Docker Desktop with Docker Compose v2 for the documented database/API stack.
- A PostgreSQL instance if running the backend directly outside Compose.

### Prepare local environment

Clone your repository URL and move to the project root:

```powershell
git clone <repository-url>
Set-Location <repository-directory>
```

From the repository root in PowerShell:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Edit `.env` before starting the app. Replace the template `SECRET_KEY` with a newly generated secret, supply `POSTGRES_PASSWORD`, and use local-only development credentials. Do not overwrite a configured `.env`.

Create a Python environment and install backend dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

The development API can be started with Docker Compose (recommended below), or with Uvicorn after configuring `DATABASE_URL` for a reachable PostgreSQL instance and applying Alembic migrations.

## Docker Compose setup

The `docker/compose.yaml` file defines the **development** stack. It defines PostgreSQL 16 (`db`), an Alembic migration job (`migrate`), and FastAPI (`api`). Its named volume is `postgres_data`; this is development data, not the unit-test or E2E database.

After preparing `.env`, validate and start the development stack from the repository root:

```powershell
docker compose --env-file .env -f docker/compose.yaml config --quiet
docker compose --env-file .env -f docker/compose.yaml up -d --build --wait
docker compose --env-file .env -f docker/compose.yaml ps
Invoke-RestMethod http://127.0.0.1:8000/health
```

The Compose API binds to `127.0.0.1:8000`. Compose starts the database, waits for its health check, runs migrations, and starts the API after migration success. Run the frontend separately as described below. To stop the development services while retaining `postgres_data`, use:

```powershell
docker compose --env-file .env -f docker/compose.yaml down
```

Do not add `-v` to the command: removing the volume deletes the development database contents.

## Database migration workflow

Alembic's configuration is in `alembic.ini`; `alembic/env.py` imports application model metadata and runs asynchronous migrations. It selects `ALEMBIC_DATABASE_URL` when present, otherwise `DATABASE_URL`. The development Compose `migrate` service runs `alembic upgrade head` after PostgreSQL becomes healthy and before the API starts.

For a directly reachable, explicitly configured database:

```powershell
python -m alembic current
python -m alembic history
python -m alembic upgrade head
```

Review the selected migration URL before running a migration. Do not point migration commands at the unit-test or E2E database unless that is the deliberate target. Generate and review schema revisions as part of development; do not edit an applied schema manually.

## Frontend setup

From the repository root, enter `frontend/`, install the locked dependencies, and start Vite:

```powershell
Set-Location frontend
npm ci
$env:VITE_API_BASE_URL = "http://localhost:8000"
npm run dev -- --host localhost --port 5173
```

The local API origin is supplied at Vite startup through `VITE_API_BASE_URL`. Visit `http://localhost:5173`. The same command can use another API origin when intentionally working with a separate stack.

Production build and lint commands:

```powershell
npm run build
npm run lint
```

## Backend test execution

Backend tests are configured by `pytest.ini`; dependencies are in `requirements-dev.txt`. From the repository root with the project virtual environment activated:

```powershell
python -m pytest -v
python -m pytest --cov=app --cov-report=term-missing
```

Set `TEST_DATABASE_URL` in the untracked `.env` file to a connection for the separately provisioned local test PostgreSQL service, for example `postgresql+asyncpg://<test-user>:<test-password>@127.0.0.1:<test-port>/transaction_ledger_test`. The test fixtures fail immediately unless the URL names `transaction_ledger_test` on `localhost` or `127.0.0.1`. They create and drop test tables in that database and install an AsyncEngine guard that blocks connections through the application-wide engine. The root development Compose file does not define this unit-test database; provision it separately and make it reachable before running database-backed tests. Never substitute `DATABASE_URL` or point `TEST_DATABASE_URL` at the development or E2E database.

**Verification status:** the isolated backend PostgreSQL test instance is currently unavailable, so this README does not claim a current backend pass count. Historical test counts are intentionally omitted until the suite can be run against the validated isolated test database.

## Frontend component and utility tests

Vitest uses jsdom and React Testing Library. From `frontend/`:

```powershell
npm test
```

The IST calendar utility tests are Node tests and run separately from the Vitest script:

```powershell
node --experimental-strip-types --test tests/istCalendar.test.ts
```

## Playwright E2E setup and execution

The browser suite targets the dedicated E2E frontend/API pair: frontend `http://localhost:5173`, API `http://localhost:8001`. It uses the E2E API with real browser requests; do not configure the test frontend to use the development API on port 8000.

First create the E2E environment only if it does not exist, then edit it on first setup:

```powershell
# From the repository root
if (-not (Test-Path .env.e2e)) {
    Copy-Item .env.e2e.example .env.e2e
    # First setup only: replace both placeholder values with distinct E2E-only secrets.
} else {
    Write-Host ".env.e2e already exists; preserving its credentials."
}
```

Start the separate E2E stack. Its preflight validates the configured database targets before PostgreSQL initialization; migrations and API startup repeat the guard before importing/running application processes.

```powershell
docker compose --env-file .env.e2e -f docker/compose.e2e.yaml config --quiet
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml up -d --build --wait e2e-api
Invoke-RestMethod http://127.0.0.1:8001/health
```

Install frontend dependencies if needed, then start the frontend pointed at the E2E API. Playwright can reuse a running Vite process on port 5173; its global setup verifies that the served API client is configured for port 8001 and refuses to run if it is not.

```powershell
Set-Location frontend
npm ci
$env:VITE_API_BASE_URL = "http://localhost:8001"
npm run dev -- --host localhost --port 5173 --strictPort
```

In another terminal, from `frontend/`, run:

```powershell
npm run test:e2e -- --workers=1 --reporter=list
```

Playwright is configured for Chromium, one worker, list reporting, screenshots only on failure, and traces retained on failure. Browser tests create uniquely marked run-scoped users and records. E2E records persist in the E2E database volume; the current setup does not perform a database-wide reset or automatic record cleanup.

## E2E database isolation and safety

The E2E infrastructure is defined in `docker/compose.e2e.yaml`, not the development `docker/compose.yaml`. It uses:

- Database: `transaction_ledger_e2e`.
- Internal database host/port: `e2e-db:5432`.
- Dedicated named volume: `transaction_ledger_e2e_postgres_data`.
- Host verification port: `127.0.0.1:55433`.
- API host port: `127.0.0.1:8001`.

Both `DATABASE_URL` and `ALEMBIC_DATABASE_URL` are composed to target the E2E database. The fail-closed `e2e_preflight.py` checks the database name, host, port, user, matching URLs, and E2E-only secret configuration without printing credentials or connecting to PostgreSQL. The E2E volume is separate from `postgres_data` and the unit-test database. Do not run E2E commands with the development Compose file, change the E2E URLs to the development database, or remove volumes to clean test records.

Stop E2E services without deleting its persistent data:

```powershell
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml stop e2e-api e2e-migrate e2e-db
```

Run-scoped identities reduce collisions between runs; they do not remove prior rows. Keep this persistent test data isolated and do not use it as development or production data.

## Known limitations

- CSV import supports the documented Union Bank header layout; other bank formats need a separate mapping.
- Budget actual-spending totals are calculated by the frontend from transaction API results; the budget response contains limits and periods, not an actual-spending aggregate.
- Recurring payment detection is not implemented.
- Backend database-backed tests require a separately available, validated PostgreSQL test database; the standard development Compose file does not provision one.
- E2E records persist between runs. The E2E project is isolated, but there is no database reset/cleanup workflow.
- Authentication rate limiting and a production deployment configuration are not included in the current implementation.

## Future improvements

- Add import adapters for additional bank statement formats.
- Add a safe, repeatable lifecycle for E2E data that preserves the strict database-target guard.
- Add distributed authentication rate limiting or trusted gateway enforcement before multi-worker production deployment.
- Add deployment and operational configuration for a chosen hosting environment.
- Explore recurring transaction detection and additional reporting once requirements are defined.
- Re-run backend integration tests and refresh coverage when the isolated unit-test PostgreSQL service is available.

---

**Project focus:** Financial transaction ledger · Budget tracking · Async API architecture · Financial data integrity · CSV ingestion · IST-aware analytics · Automated testing
