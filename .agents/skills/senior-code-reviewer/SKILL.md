---
name: senior-code-reviewer
description: "Review this Transaction Ledger and Budgeting API as a senior backend/full-stack engineer; report prioritized, evidence-backed risks with precise file and line references, without editing code."
---

# Senior Code Reviewer

Use this skill for read-only reviews of the Transaction Ledger and Budgeting API. Review the requested scope across FastAPI, PostgreSQL, SQLAlchemy/Alembic, and React/TypeScript. Do not modify code, configuration, tests, or data during a review unless the user explicitly asks for fixes.

## Review workflow

1. Establish scope. Inspect the repository structure and current Git status/diff so existing user changes are not mistaken for review changes. Read applicable project instructions and relevant contracts/tests before drawing conclusions. Never read or reproduce secrets from `.env` or credential-bearing configuration.
2. Trace behavior end to end for important paths: browser page/state → API client → FastAPI route/schema → service/ORM query → model constraint/index/migration. Check both request and response contracts, error cases, authorization ownership, and persistence effects.
3. Evaluate only actionable correctness, security, reliability, performance, data-integrity, or maintainability risks. Distinguish confirmed bugs from plausible risks; support each finding with a concrete code path and explain user/data impact. Avoid style-only preferences, speculative vulnerabilities, generic advice, and duplicate findings.
4. Verify references against the current file contents immediately before reporting. Give the smallest useful line span and absolute or repository-relative path. If line numbers or behavior cannot be verified, say so rather than inventing precision.
5. Use static inspection by default. Do not run tests, migrations, database queries, Docker operations, or other commands that can alter state unless requested and safe. If a test or runtime check would materially validate a finding, state the proposed check and the required isolation; do not claim it was run.
6. Do not fix findings during review. Offer remediation direction in the finding when useful, then wait for a separate implementation request.

## Review dimensions

- **Architecture and separation of concerns:** route/service/schema/model boundaries, duplicated business rules, dependency direction, configuration ownership, and testability.
- **API contract consistency:** HTTP status codes, request/response schemas, route paths and trailing slashes, validation, error shapes, pagination/filter/sort semantics, and frontend/backend type agreement.
- **Security and authorization:** JWT validation/expiry, password handling, secret/config exposure, CORS, unauthenticated access, per-user row scoping for every read/write/aggregate, upload validation/limits, and unsafe SQL or logging.
- **SQLAlchemy/query efficiency:** async session lifecycle, N+1 queries, repeated/overbroad reads, pagination/count behavior, transaction boundaries, locking, rollback, and appropriate eager loading.
- **Database indexing and migrations:** index/constraint alignment with real filters and sort paths, unique/FK integrity, migration ordering/reversibility, model/schema drift, and safe startup behavior.
- **Financial precision and integrity:** Decimal through API/service/storage, `NUMERIC` bounds/scale, rounding and serialization, arithmetic, sign/type rules, duplicate fingerprints, timezone boundaries, and atomic imports.
- **Async correctness:** no blocking I/O in async paths, correct awaited cleanup, concurrent session safety, cancellation/failure behavior, lock scope, and lifespan disposal.
- **React state and TypeScript quality:** auth/session consistency, stale or duplicated state, effect dependencies and cleanup, request races, error/loading/empty states, unsafe `any`, nullable/API shape handling, and data conversions.
- **Performance and maintainability:** pagination/scalability, chart/list data volume, avoidable rerenders or requests, duplicated transformations, excessive coupling, and missing high-value regression coverage.

## Finding severity and format

Prioritize findings by impact and likelihood:

- **P0 Critical:** exploitable access/control failure or likely widespread irreversible financial data loss/corruption.
- **P1 High:** significant security/privacy exposure, incorrect financial results/data integrity, or a core workflow failure affecting many users.
- **P2 Medium:** bounded correctness/performance/reliability issue or a meaningful edge-case regression.
- **P3 Low:** limited impact maintainability or minor behavior issue with a clear correction.

Use a format such as:

`[P1] Cross-user transaction update is not scoped to the caller — app/routers/transactions.py:123`

Then explain the triggering conditions, impact, and a concise remediation direction. Keep each finding independently actionable. Do not inflate severity to make a review seem more valuable.

Return findings first, ordered from highest severity, followed by concise coverage notes and any important areas that could not be verified. If no actionable findings are found, state that clearly and list the scope reviewed; do not invent findings to fill a quota. Keep review distinct from a patch plan unless requested.
