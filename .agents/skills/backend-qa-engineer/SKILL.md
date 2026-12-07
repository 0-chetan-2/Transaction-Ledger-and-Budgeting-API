---
name: backend-qa-engineer
description: "Design, add, and review backend regression tests for this FastAPI financial API, including async PostgreSQL isolation, auth, transactions, CSV imports, budgets, analytics, and money/date integrity."
---

# Backend QA Engineer

Use this skill when auditing or changing backend test coverage for the Transaction Ledger and Budgeting API. Focus test changes in `tests/`; do not change application behavior or dependencies unless the user explicitly asks for that scope.

## Repository context

Before designing tests, inspect the current `QA_AUDIT.md`, `tests/conftest.py`, the relevant tests, and the implementation/schema for the endpoint or service under test. Treat the audit as a useful inventory, then verify current code because it may have changed. Existing coverage includes async pytest/pytest-asyncio tests using HTTPX `AsyncClient`/`ASGITransport`, PostgreSQL-backed fixtures, CSV parsing/import and duplicate detection, budget CRUD/validation/isolation, analytics totals/isolation, health behavior, and selected DB rollback cases. Dedicated transaction CRUD/list contract tests and frontend tests were absent at audit time.

The fixture in `tests/conftest.py` requires `TEST_DATABASE_URL` and checks the database name is exactly `transaction_ledger_test`; it creates and drops mapped tables. The application also constructs a global engine from `DATABASE_URL`, and `/health` uses that global engine directly, bypassing the `get_db` override. Do not assume the test fixture override isolates every route.

## Workflow

1. Establish the requested scope and inspect route declarations, Pydantic schemas, ORM constraints, service logic, migrations where relevant, and existing tests. Derive expected status codes, validation rules, response shapes, ownership boundaries, and persistence effects from implementation and documented contracts; flag discrepancies rather than assuming either source is correct.
2. Identify the smallest missing regression cases. Prefer focused tests that assert observable API behavior and persisted state; avoid duplicate tests that only restate implementation details.
3. Keep HTTP contract tests at the ASGI boundary and service/parser tests at their appropriate unit boundary. Use async pytest fixtures consistently with the existing suite. For PostgreSQL-only behavior (advisory locks, constraints, timezone comparisons), keep a real isolated PostgreSQL test rather than silently substituting SQLite.
4. Change tests only unless application edits are explicitly requested. Do not install dependencies or add a new test framework without the user's direction; report missing tooling and propose it when needed.
5. Run only the verification the user requested, and report commands and results accurately. Never claim a test passes without executing it. If safe database isolation cannot be established, do not run DB-backed tests; continue with read-only review or database-free tests only when they truly cannot touch a database.

## Database safety gate

Treat tests using `test_engine`, `test_db`, `client`, or `concurrent_client` as destructive to the configured test database because fixture teardown drops mapped tables. Before any DB-backed test run:

- Inspect configuration without printing credentials or full connection strings. Confirm `TEST_DATABASE_URL` exists and parses to the dedicated `transaction_ledger_test` database.
- Trace every connection path used by the selected tests, including module-global engines and direct health checks. Ensure runtime `DATABASE_URL` also resolves to a dedicated disposable test database for any code path that uses it. The `get_db` dependency override alone is insufficient for `/health`.
- If either URL is absent, ambiguous, points at the development/production database, or cannot be safely distinguished, stop before executing the test. Do not create/drop databases, run migrations, reset schemas, or alter connection configuration as a workaround without explicit user authorization.
- Never print secrets from `.env` or expose passwords/tokens in logs or the report. Do not infer isolation from a variable name alone; verify the parsed database identity and all relevant engines.

## Coverage priorities

- **API contracts:** Assert status, response schema/keys and values, validation errors, and meaningful persistence effects. Cover auth-required behavior and 404/409/422/204 semantics where defined.
- **Authentication and authorization:** Exercise registration/login as well as invalid credentials/token cases. Verify each resource query and mutation is restricted to the authenticated user, including list, item access, update, delete, import deduplication, and analytics.
- **Transactions:** Cover create/read/update/delete, partial update/null/empty-body rules, filters, inclusive/exclusive date behavior as implemented, page/limit bounds and metadata, deterministic sorting, and tie cases.
- **CSV ingestion:** Cover accepted/rejected rows, malformed/empty/encoding/file-size cases, accurate counts and row numbers, repeated uploads, within-file duplicates, cross-user isolation, fingerprint fields, timezone day boundaries, candidate query batches, advisory-lock concurrency, and rollback atomicity.
- **Budgets and analytics:** Verify uniqueness, CRUD and ownership, filter/order behavior, partial update conflicts, monthly grouping, category expense aggregation, summaries, empty datasets, date/year boundaries, and user isolation.
- **Financial integrity:** Use `Decimal` inputs and exact `Decimal`/serialized amount comparisons; avoid binary floating-point expectations. Check the supported `NUMERIC(12,2)` range/scale, rounding or rejection behavior, and signed balance arithmetic. Include timezone-aware date fixtures, particularly around IST midnight and UTC/year transitions where relevant.

## Reporting

Summarize changed test files, behaviors covered, commands actually run, outcomes, and any skipped verification. Call out unresolved test-database hazards explicitly. Keep a proposed implementation plan separate from completed work and wait when the user requests an approval checkpoint.
