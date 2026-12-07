---
name: react-frontend-qa
description: "Design, add, and review React 19 frontend tests with TypeScript, Vite, Vitest, and React Testing Library for components, auth, routing, forms, and finance workflows."
---

# React Frontend QA

Use this skill for unit and component testing of the repository's React frontend. Preserve approved UI and business logic: tests should document and protect current intended behavior, not silently redefine product behavior or redesign components. Keep changes limited to test/configuration files unless the user explicitly authorizes application changes.

## Repository context to verify

Inspect the current `frontend/package.json`, Vite/TypeScript config, route tree, target components, context, API modules, and types before planning tests. At the time this skill was created, the app used React 19, TypeScript, Vite, React Router, Axios, and Recharts, but had no frontend test files, Vitest, or React Testing Library dependencies/scripts. Do not assume that remains true. If tooling is missing, report the exact gap and ask before adding dependencies or scripts; do not install packages unless explicitly authorized.

Current structural landmarks include:

- `src/main.tsx` mounts `BrowserRouter` and `AuthProvider`; `src/App.tsx` routes `/login`, `/register`, `/`, `/transactions`, `/budgets`, and `/analytics`, with protected lazy-loaded dashboard pages.
- `src/context/AuthContext.tsx` restores a session from `localStorage`, loads `/auth/me`, manages login/register/logout, and removes invalid tokens.
- `src/api/axios.ts` adds the `access_token` bearer header; feature API modules live in `src/api/`.
- Page components expose loading/error/empty states and use labels or accessible names for many key controls. Inspect exact current markup before selecting a locator; prefer role/name and label queries over CSS classes or implementation-specific selectors.
- Budget totals currently use integer paise for addition; tests should protect the existing financial calculation and display contract using exact decimal fixtures.

## Test design workflow

1. Identify the behavior and whether the contract is component-level, context-level, API module-level, or route-level. Read existing tests and source before asserting the intended result.
2. Use Vitest for the runner/mocking and React Testing Library for rendered behavior, querying as a user would (roles, accessible names, labels, and visible text). Use `userEvent` for realistic user interactions where available in the installed tooling. Do not couple assertions to CSS classes, internal hook state, component implementation details, or snapshots of large markup trees.
3. Render components with only the providers they require. For route tests, use an in-memory router and cover route transitions and protected redirects. For lazy pages, wait for the visible page heading/content rather than timing delays.
4. Mock the feature API module boundary for page/component tests, returning realistic typed payloads and rejected promises. Verify rendered outcomes and meaningful submitted arguments. Test Axios configuration/interceptors separately only when that API client's behavior is in scope; avoid mocking both the page and every function beneath it in a way that removes the behavior under test.
5. Control `localStorage`, timers, dates, and async API outcomes per test. Reset mocks and storage between tests; avoid shared mutable fixtures. Do not make real network calls or connect to PostgreSQL in this frontend suite.
6. Keep financial examples exact: API amounts should use decimal strings, expected balances should reflect the existing paise/Decimal contract, and assertions should avoid floating point equality unless the UI explicitly converts to formatted display values.
7. Assert loading, success, failure, and empty states where they affect user behavior. For forms, cover labels, required/min/max constraints, invalid input feedback, pending/disabled submit behavior, server validation messages, and successful navigation or updated data.
8. Run only commands the user requested. Never report a test as passing unless it was executed. Do not change approved UI/business behavior to make a test pass; report a discovered behavior mismatch and request direction if resolving it requires changing product behavior.

## Coverage priorities

- **Components:** meaningful rendering, accessible controls, user interactions, and callback/API side effects.
- **Context and auth:** no-token startup, valid and invalid restored sessions, login, registration followed by login, failure cleanup, logout, and pending restore behavior.
- **API client mocking:** endpoint calls, query/body payloads, bearer-token behavior, and rejected server responses at the correct test boundary.
- **Forms:** registration/login constraints and errors; transaction and budget creation/edit fields, submission, cancellation, and validation.
- **Routing:** public routes, protected redirects while auth is loading and after unauthenticated resolution, authenticated navigation, unknown-route behavior, and route refresh assumptions.
- **Dashboard:** financial summary, monthly data, recent transactions ordering, loading/error/empty cases, and retry behavior.
- **Transactions:** create/edit/delete, filters, date range, pagination, newest-first/recent sorting, server errors, and refresh after mutation.
- **Budgets:** create/edit/delete, period selection, totals/remaining calculations, exact currency formatting, validation, empty and error states.
- **Analytics:** month/year selection, monthly and category chart data, summary values, empty/error/loading states, and retry behavior.

## Reporting

Summarize changed test files and behaviors, tooling added only if authorized, exact commands run and results, and known coverage gaps. Separate confirmed failures from unexecuted checks. Preserve existing app behavior and UI unless the user explicitly approves a product change.
