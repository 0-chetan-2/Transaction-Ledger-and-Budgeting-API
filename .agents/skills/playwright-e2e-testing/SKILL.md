---
name: playwright-e2e-testing
description: "Plan, implement, and diagnose browser end-to-end tests for this React and FastAPI finance app, with isolated test data, reliable selectors, and useful failure artifacts."
---

# Playwright E2E Testing

Use this skill for browser-level validation of the Transaction Ledger and Budgeting API. Before choosing selectors, fixtures, or routes, inspect the current frontend components and API client, backend route/schema contracts, Compose configuration, and existing tests. Do not assume the repository's current code matches any prior audit.

## Repository-specific starting points

- The React app uses React Router routes `/login`, `/register`, `/`, `/transactions`, `/budgets`, and `/analytics`. Dashboard pages are lazy-loaded behind `ProtectedRoute`; direct refreshes of protected routes and unauthenticated redirects need explicit browser coverage.
- The dashboard has semantic nav links named Overview, Transactions, Budgets, and Analytics. It exposes accessible names for sidebar open/close, sign out, transaction edit/delete and pagination. Login/register inputs have associated labels; month/year and type filters have accessible labels. CSV upload uses a file input and visible import modal/result text.
- Many page form controls have labels, but some action buttons rely on visible text or have repeated generic names. Inspect surrounding markup and use role/name scoped to a row, dialog, or form. Prefer `getByRole`, `getByLabel`, and stable visible text. Do not invent `data-testid` attributes or use CSS classes, positional selectors, or fragile DOM structure when an accessible locator works. If the UI has no reliable semantic hook, identify the gap and only add a test id when application changes are in scope.
- Frontend APIs call FastAPI auth, transactions, budgets, and analytics routes through Axios. `VITE_API_BASE_URL` configures the base URL and the client reads `access_token` from local storage. Confirm the actual API origin and run configuration rather than assuming a port.
- The frontend package currently has Vite/React/TypeScript/Oxlint but no Playwright dependency, config, or E2E scripts. Do not install packages without explicit authorization; if asked to implement E2E tests and Playwright is absent, report the dependency gap and request/await authorization before installation or propose the files/commands without executing them.
- Compose currently defines PostgreSQL, a migration service, and the API only; its database and persistent volume are the normal `transaction_ledger` environment. Never point E2E mutations at that Compose database.

## Safe test data and environment

Every test run must target an explicitly disposable, isolated environment. Use a dedicated test API/database and unique test users/data per run. Before running browser tests, inspect environment configuration without printing secrets and verify the browser base URL, API base URL, runtime `DATABASE_URL`, and test database all resolve to the dedicated test stack. The backend's pytest fixture guard on `TEST_DATABASE_URL` does not protect the app's module-global engine; `/health` uses that engine directly. A dependency override alone is not sufficient proof of isolation.

Never delete, truncate, reset, migrate destructively, or overwrite data in a development or production database. Never use the existing Compose persistent volume for test cleanup. Prefer run-scoped records and ordinary API cleanup limited to known run-owned IDs when the target is confirmed disposable. If isolation, target identity, or cleanup scope is unclear, stop before actions that create, update, or delete backend data; continue with read-only inspection and report what must be configured.

## Browser test workflow

1. Inspect current routes, accessible names, form labels, API calls, server validation, and expected response/status behavior. Build locator choices from the live DOM/source rather than guessed selectors.
2. Establish a dedicated test stack and unique run identity. Keep credentials and tokens out of source control, screenshots, logs, and failure summaries. Do not bypass UI auth by injecting tokens unless the scenario specifically isolates an authenticated page and the test still validates the intended browser behavior elsewhere.
3. Cover end-to-end flows through the UI and verify both visible results and backend persistence where appropriate:
   - Register, login, invalid login, session restore on reload, protected route redirect, logout, and post-logout protection.
   - Transaction create/read/update/delete; date/type/category filters; pagination; sort order including the most recent transactions; check persisted values and exact displayed amounts.
   - CSV selection/import, invalid file feedback, inserted/duplicate/rejected counts, and imported rows in the transaction list.
   - Budget creation/edit/deletion, period filters, totals/remaining calculations and validation.
   - Analytics monthly/category totals and empty/error states based on known test transactions.
   - Sidebar navigation, active route, direct navigation to each protected URL, refresh on each route, and mobile navigation when requested/in-scope.
4. Use deterministic seed data with fixed dates and exact decimal strings. Avoid depending on current date unless testing the current-period default. Ensure records are isolated by generated email/category/run marker.
5. Wait on observable state (URL, response, visible row/result, loading completion), not arbitrary sleeps. Use API response waits only when they clarify a browser action; retain assertions on what the user sees.
6. On failure, preserve a screenshot and useful trace/video/network or console context when enabled. Name artifacts by test and run; redact secrets and sensitive financial values where real data could appear. Report the first meaningful failure, reproduction steps, browser/environment, and artifact paths. Do not claim success when the run did not complete.
7. Clean up only records created by the current run through the isolated test API/database. If cleanup fails, report remaining run identifiers; never widen cleanup to all records or tables.

## Test structure and diagnostics

Keep tests organized by user workflows (auth, transactions, imports, budgets, analytics, routing) with shared fixtures for isolated base URLs, run IDs, and test users. Use page objects/helpers only for repeated interactions; keep assertions explicit at the scenario level. Favor API seeding only when it materially speeds setup and the browser still performs the behavior under test. Do not hide product regressions with broad retries, ignored errors, or assertions that merely confirm a request was sent.

When asked only to review or design, do not execute tests or change application code. When implementing tests, keep changes scoped to E2E infrastructure/test files unless UI accessibility hooks are explicitly in scope. Report dependencies/configuration gaps, exact commands attempted, passed/failed/skipped scenarios, and screenshots/traces produced.
