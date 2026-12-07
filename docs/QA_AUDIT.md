# QA Automation Audit

**Scope:** Static inspection of the repository on 2026-11-12. No tests, lint, builds, Docker commands, migrations, or database operations were run. No application code or dependencies were changed.

## Executive summary

The repository has a meaningful asynchronous pytest backend suite: 59 test functions cover CSV parsing/import, authentication basics, budgets, analytics, health checks, and selected database failures. The most substantial coverage is CSV ingestion and budget behavior. Direct CRUD and boundary coverage for the core transaction API is conspicuously absent. Frontend code has no test files or test runner/dependencies. Docker Compose, migration behavior, and an end-to-end frontend/backend flow are also untested in the checked-in test setup.

The test fixture requires an explicitly configured `TEST_DATABASE_URL` whose database name must be exactly `transaction_ledger_test`; it creates and drops all mapped tables there. This is a useful safety gate for fixture-backed database tests. However, the app's global engine is constructed from `DATABASE_URL` at import time, and `/health` uses that engine directly rather than the overridden `get_db` dependency. Consequently, at least the health-check integration tests may connect to the normal configured database. This is an isolation gap to close before running the suite in an environment where touching the development database is prohibited.

## Repository structure

### Backend

- `app/main.py`: FastAPI app, lifespan cleanup, CORS, health endpoint, router registration.
- `app/core/`: settings/configuration, JWT/password security, current-user dependency.
- `app/db/`: SQLAlchemy declarative base and async engine/session dependency.
- `app/models/`: user, transaction, and budget ORM models.
- `app/schemas/`: request/response validation for users, transactions, budgets, and analytics.
- `app/routers/`: auth, transactions/CSV import, budgets, analytics.
- `app/services/`: CSV parsing/deduplication and analytics query logic.
- `alembic/`: async migration environment and two revisions (initial schema and transaction indexes).
- `tests/`: pytest fixtures and backend test modules (listed below).
- `scripts/benchmark_csv_dedup.py`, `docs/performance-benchmark.md`: benchmark tooling/documentation, not an automated correctness suite.

### Frontend

- `frontend/src/App.tsx`, `main.tsx`, CSS files: React app startup, routes, global styles.
- `frontend/src/api/`: Axios client and auth, health, budget, transaction, and analytics calls.
- `frontend/src/components/`: protected route, CSV import modal, dashboard layout.
- `frontend/src/context/AuthContext.tsx`: session restore, login/register/logout state.
- `frontend/src/pages/`: login/register, dashboard, transactions, budgets, analytics.
- `frontend/src/types/`: API-facing TypeScript types.
- `frontend/public/`, `frontend/src/assets/`: static assets.
- Vite and TypeScript project configuration are present. No frontend test directory or test files were found.

## Existing test coverage

There are 59 functions named as tests under `tests/` (63 `test_*` functions including four fixtures in `conftest.py`). The suite is configured through `pytest.ini` with `asyncio_mode = auto` and `tests` as its test path.

| Area | Existing coverage observed | Important missing/limited cases |
|---|---|---|
| Auth | Current-user lookup, authenticated `/auth/me`, unauthenticated rejection | Registration endpoint, duplicate email, login success/failure, password hashing, malformed/expired/tampered JWTs, token expiry |
| Transactions | Create is exercised as setup in other tests; transaction commit rollback/retry; analytics fixtures create income/expense records | Dedicated CRUD/list contract tests: get, update, delete, ownership denial, pagination, sorting, filters, invalid query combinations, schema boundaries, Decimal precision/rounding |
| CSV parsing/validation | Headers, debit/credit interpretation, invalid amounts/dates, row rejection, summary, fingerprints and candidate keys | Encoding errors, empty uploads, malformed CSV variants, very large row counts/batching boundary, Unicode/whitespace edge cases, CSV formula/content handling |
| CSV import API | Valid upload, re-upload deduplication, mixed valid/rejected rows, unauthenticated request, ownership-specific dedup, file-type/header/size rejection, advisory-lock serialization, rollback | Invalid UTF-8 route branch, empty upload route branch, exact 5 MiB boundary, batches above 200 candidate keys, DB errors beyond selected rollback path, differing descriptions/references collision behavior |
| Budgets | Create/list/filter/get/update/delete, uniqueness conflict, amount/month validation, empty/null update, duplicate-on-update, ownership and auth checks | Year boundaries, category/amount/period update combinations, list ordering, all unauthorized verbs/paths, concurrent duplicate creation, transaction rollback on non-integrity failures |
| Analytics | Monthly/category/summary calculations, empty-user results, user isolation | Year/month boundary and timezone cases, transaction date edge inclusivity, Decimal precision extremes, invalid query limits, more category ordering/tie cases |
| Health/database failures | Healthy response and a mocked disconnected health response; selected commit/import failures and recovery | Health tests currently use the global app engine; startup/shutdown lifecycle; DB pool disposal; migration/schema compatibility; additional failure modes |
| Frontend | None found | Component, route, auth state, API client, form validation, chart rendering, import flow, and browser-level regressions |
| Deployment/integration | No Compose, Docker, Alembic, or browser end-to-end tests found | Service health/dependency ordering, migration application, fresh-volume startup, API/UI integration, CORS and production-like config |

The root `README.MD` says “60 tests passed.” That statement is documentation only; it was not verified as part of this inspection. No outcome is asserted here.

## Test frameworks and dependencies

### Present

- Backend: `pytest==9.2.0`, `pytest-asyncio==1.4.1.post1`, and `httpx==0.28.1` are pinned in `requirements.txt`. The tests use `httpx.AsyncClient` with FastAPI `ASGITransport`.
- Database integration support: SQLAlchemy async engine/session APIs and `asyncpg` are in the dependency set. Tests create a real PostgreSQL schema/database rather than using an in-memory substitute.
- Frontend lint/build: `oxlint` is a dev dependency; TypeScript and Vite are configured.

### Not present in the checked-in manifests

- Frontend unit/component tooling: no Vitest/Jest, React Testing Library, or DOM test environment dependency/script.
- Browser end-to-end tooling: no Playwright or Cypress dependency/configuration.
- Backend coverage reporting: no `pytest-cov`/coverage dependency or coverage command/configuration.
- Backend lint/type-check tooling: no Ruff, Flake8, mypy, or equivalent declared in `requirements.txt`.

## Database and test isolation

- Runtime settings read `DATABASE_URL` and `SECRET_KEY` from environment/`.env`; `app/db/session.py` creates a module-global async engine from runtime `DATABASE_URL` during import.
- `tests/conftest.py` loads `.env`, then requires `TEST_DATABASE_URL`. It rejects the URL unless its database component is exactly `transaction_ledger_test`.
- The `test_engine` fixture runs `Base.metadata.create_all()` and later `drop_all()` against that URL. Those are destructive schema operations, though restricted by the name check to the intended test database.
- Request fixtures override FastAPI's `get_db` dependency to use the fixture session. Concurrent import tests use separate sessions against the same test engine.
- `/health` queries the global runtime engine directly, outside `get_db`. The test dependency override therefore does not isolate that endpoint from `DATABASE_URL`. The health check also performs a real connection attempt (one health test monkeypatches it for the failure case).
- `.env.example` does not define `TEST_DATABASE_URL`. The tests therefore cannot be assumed runnable from the example configuration alone; external test environment setup is required.
- Compose defines only the `transaction_ledger` service database and persistent volume, not a separate test database or test service. No test-specific compose profile/configuration is present.
- `alembic/env.py` chooses `ALEMBIC_DATABASE_URL` when set, otherwise runtime `DATABASE_URL`; migration code was inspected but not executed.

## Docker Compose inspection

`compose.yaml` defines PostgreSQL 16 (`db`), a one-shot `migrate` service, and the FastAPI `api` service. The app waits for healthy PostgreSQL and successful migrations. PostgreSQL data persists in `postgres_data`; the API binds to localhost port 8000 and has a `/health` container check. Required `POSTGRES_PASSWORD` and `SECRET_KEY` variables are interpolated as required values. Compose has no frontend service and no isolated test database/service. Static inspection only; container behavior was not exercised.

## API contracts observed in source

All protected routes depend on bearer JWT authentication and current-user lookup. Request validation is primarily defined by Pydantic schemas and FastAPI query constraints. Trailing slash behavior follows the route declarations (`/` on create/list; path parameters on item routes).

| Method and path | Contract observed |
|---|---|
| `GET /health` | Returns `{status: "healthy", database: "connected"}` on successful `SELECT 1`; returns 503 with unhealthy/disconnected detail on exception. |
| `POST /auth/register` | JSON `username` (3–50), valid email, password (min 8); returns `UserResponse` with 201; duplicate email returns 409. |
| `POST /auth/login` | JSON email/password; returns `{access_token, token_type}`; unknown email or invalid password returns 401. |
| `GET /auth/me` | Bearer-protected `UserResponse`. |
| `POST /transactions/` | Bearer-protected `TransactionCreate`; positive Decimal amount (12 digits/2 decimal places), type income/expense, category 1–100, datetime; returns `TransactionResponse` with 201; source is set to `manual`. |
| `POST /transactions/import` | Bearer-protected multipart `file`; CSV only, non-empty, maximum 5 MiB, UTF-8-SIG decoded; returns filename/user id, row counts, inserted/duplicate counts, rejected row details; selected DB errors return 500 after rollback. |
| `GET /transactions/` | Bearer-protected list envelope `{total,page,limit,total_pages,transactions}`. Page >=1; limit 1–100; optional category, type, start/end datetime; sort is transaction_date or created_at. Start later than end returns 422. |
| `GET /transactions/{transaction_id}` | Own record only; `TransactionResponse`, or 404. |
| `PUT /transactions/{transaction_id}` | Own record only; partial `TransactionUpdate`; empty body and explicit nulls on required fields rejected; returns response or 404/422. |
| `DELETE /transactions/{transaction_id}` | Own record only; returns 204 or 404. |
| `POST /budgets/` | Category 1–100, positive Decimal amount (12/2), month 1–12, year 2000–2100; returns 201 response; duplicate user/category/month/year returns 409. |
| `GET /budgets/` | Own budgets, optional month/year filters, ordered year desc, month desc, category asc; returns array. |
| `GET /budgets/{budget_id}` | Own budget response or 404. |
| `PUT /budgets/{budget_id}` | Partial update, explicit null/empty body rejected, duplicate period returns 409; own budget only. |
| `DELETE /budgets/{budget_id}` | Own budget only; 204 or 404. |
| `GET /analytics/monthly?year=...` | Authenticated monthly response; required year 2000–2100; returns per-month income, expenses, balance. |
| `GET /analytics/categories?month=...&year=...` | Authenticated category expense totals; month 1–12 and year 2000–2100 required. |
| `GET /analytics/summary` | Authenticated total income, expenses, and net balance. |

## Linting and build commands

- Backend test command documented: `pytest`; no backend lint, formatting, static type-check, coverage, or build command is declared.
- Frontend `frontend/package.json`: `npm run lint` invokes `oxlint`; `npm run build` invokes `tsc -b && vite build`; `npm run dev` and `npm run preview` are also configured.
- Neither lint nor build was run. No frontend test command exists in package scripts.

## Highest regression risks

1. **Cross-user financial data exposure:** transaction, budget, and analytics queries must always scope by authenticated user. Budgets/analytics have some isolation tests, but transaction item/list/update/delete ownership and filtering lack direct tests.
2. **Test database isolation leak:** health tests can use the global runtime engine and `DATABASE_URL`, despite the test fixture override. The fixture's guarded `drop_all` also makes correct `TEST_DATABASE_URL` setup essential.
3. **Transaction CRUD/list regressions:** the primary transaction operations and pagination/filter/sort contract have no dedicated test module identified.
4. **CSV duplicate correctness and concurrency:** current coverage is comparatively strong, but fingerprint semantics, timezone day boundaries, batch boundaries, file parsing and error branches are high-impact financial integrity concerns.
5. **Authentication lifecycle/security:** tests do not exercise registration/login validation, wrong passwords, duplicate registration, malformed/expired tokens, or token algorithm/claim edge cases.
6. **Money/date edge cases:** Decimal precision and SQL `NUMERIC(12,2)` behavior, timezone conversion, inclusive date filters, and analytics year boundaries can silently produce incorrect balances or duplicate decisions.
7. **Frontend/API contract drift:** no frontend tests verify API payloads, auth token persistence, protected routes, error states, CSV import outcomes, or chart data mapping.
8. **Migration/deployment drift:** no automated check verifies a fresh database can migrate to head or that Compose dependency/health behavior works from a clean setup.

## Prioritized testing implementation plan

### P0 — Make test execution safely isolated

1. Refactor the health endpoint/test seam so health checks can be pointed at an isolated test engine (or unit-test the route through a patched engine) without any path to the normal development database.
2. Add an explicit safe test configuration and a guard that fails closed unless both database identity and environment indicate test-only use. Ensure fixture cleanup can only target the isolated test database.
3. Separate app construction/settings from import-time global engine creation where needed so tests can inject their database cleanly.

### P1 — Cover high-impact backend contracts

4. Add transaction API tests for create/get/list/update/delete, ownership rejection, unauthenticated access, pagination, both sort modes, filters, reversed date ranges, invalid query values, empty/null updates, and Decimal limits.
5. Expand authentication tests for registration/login success and failures, duplicate email, password hashing behavior, malformed/expired/tampered JWTs, and deleted/nonexistent users.
6. Extend CSV tests for empty and invalid-encoding uploads, exact size limit, >200 candidate batching, timezone/date boundaries, fingerprint fields, and rollback behavior across failures.
7. Add budget edge tests for year limits, ordering, update combinations, cross-user access on every operation, concurrent uniqueness, and unexpected database errors.
8. Add analytics boundary tests for UTC/year transitions, date inclusion, zero-only and mixed-sign result shapes, category ordering, and precise Decimal totals.

### P2 — Frontend regression suite

9. Choose and add a frontend unit/component test stack (Vitest with React Testing Library and a DOM environment is a conventional fit for the current Vite app), then cover AuthContext/session restoration, protected/public routes, forms, API error handling, transaction/budget flows, CSV import modal, and analytics chart input mapping.
10. Add API client tests for base URL, bearer header behavior, and response/error handling without network calls.

### P3 — Integration and quality gates

11. Add isolated PostgreSQL integration coverage for Alembic upgrade from an empty database and schema constraints/index expectations.
12. Add Docker Compose smoke coverage for database readiness, migration completion, API health, and documented port/service behavior, using disposable test resources.
13. Add browser-level happy paths for register/login, create transaction/budget, CSV import, analytics display, logout, and cross-user access.
14. Add coverage reporting and a backend lint/type-check command; establish thresholds only after measuring a baseline and agreeing on excluded/generated code.
15. Keep README test counts/results generated from actual CI output rather than presenting historical pass statements as current evidence.

**Approval checkpoint:** This report completes the requested inspection phase. No tests have been run and no application code has been changed. The prioritized plan is ready for review; implementation should begin only after your approval.
