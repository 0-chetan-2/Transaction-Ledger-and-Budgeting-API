# Transaction Ledger and Budgeting API — Agent Instructions

## Project Architecture
- Backend: FastAPI, PostgreSQL, SQLAlchemy 2.0, Alembic, JWT.
- Frontend: React 19, TypeScript, Vite, Tailwind CSS.
- Charts: Recharts.
- Infrastructure: Docker Compose.

## Architecture Rules
- Inspect existing code before modifying it.
- Follow the existing project architecture and naming conventions.
- Keep API routers, services, schemas and models appropriately separated.
- Avoid duplicate business logic.
- Preserve existing API contracts unless explicitly approved.
- Do not rewrite working components unnecessarily.

## Financial Data Integrity
- Use Decimal and PostgreSQL NUMERIC for money.
- Never use floating-point arithmetic for financial calculations.
- Preserve transaction ownership checks.
- Prevent duplicate transaction imports.
- Preserve database transaction integrity.
- Test date and timezone boundaries.

## Frontend Rules
- Use existing React components and styling conventions.
- Preserve approved dashboard, budgets and analytics logic.
- Maintain TypeScript type safety.
- Handle loading, empty and error states.
- Do not introduce unnecessary dependencies.

## Testing Rules
- Inspect existing tests before adding new ones.
- Never claim a test passed unless it was executed.
- Use isolated test databases.
- Never run destructive operations against development data.
- Add regression tests for reproducible bugs.
- Report test results accurately.

## Docker Safety
- Inspect compose.yaml before running Docker commands.
- Never use docker compose down -v without explicit approval.
- Do not delete PostgreSQL volumes.
- Rebuild the correct service when Python application code changes.
- Verify container health after rebuilding.

## Workflow
1. Inspect.
2. Explain the proposed change.
3. Implement only the approved scope.
4. Run relevant tests.
5. Run lint and build where applicable.
6. Report modified files and actual results.

Do not silently modify unrelated functionality.