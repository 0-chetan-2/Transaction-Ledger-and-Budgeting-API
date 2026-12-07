# Transaction Ledger & Budgeting API

A full-stack personal finance application for managing a user-scoped financial ledger, monthly category budgets, and IST-aware cashflow analytics. Built with **FastAPI**, **PostgreSQL 16**, **SQLAlchemy 2 (async)**, **Alembic**, and a **React 19 + TypeScript + Recharts** frontend.

---

## Core Engineering Highlights

- **Financial Precision:** Monetary values use Python `Decimal` and PostgreSQL `NUMERIC(12, 2)` across models, schemas, and aggregations—eliminating floating-point drift.
- **Idempotent CSV Ingestion:** Parses Union Bank CSV statements with row-level validation, deterministic transaction fingerprinting, and per-user PostgreSQL advisory locks (`pg_advisory_xact_lock`) to prevent race-condition duplicates during concurrent uploads.
- **Canonical IST Reporting:** Stores timestamps as timezone-aware `timestamptz` and evaluates monthly/yearly analytics and budget boundaries in `Asia/Kolkata` (`UTC+05:30`).
- **Authentication & Isolation:** Argon2 password hashing, HS256 JWT bearer authentication, and strict `user_id` query scoping across all endpoints.
- **Isolated E2E Infrastructure:** Dedicated E2E Docker Compose stack (`compose.e2e.yaml`) guarded by a fail-closed Python preflight validator (`e2e_preflight.py`) to guarantee test runs never touch development data.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (Async), Alembic |
| **Database** | PostgreSQL 16, `asyncpg` |
| **Security** | JWT (`HS256`), `pwdlib` (Argon2) |
| **Frontend** | React 19, TypeScript, Vite, React Router, Tailwind CSS v4, Recharts |
| **Testing** | Pytest, `pytest-asyncio`, Vitest, React Testing Library, Playwright (Chromium) |
| **Containers** | Docker, Docker Compose v2 |

---

## Project Structure

```text
.
├── app/
│   ├── core/                 # Settings, JWT/Argon2 security, auth dependencies
│   ├── db/                   # SQLAlchemy declarative base & async session factory
│   ├── models/               # User, Transaction, and Budget ORM models
│   ├── routers/              # Auth, transactions, budgets, and analytics endpoints
│   ├── schemas/              # Pydantic request/response contracts
│   ├── services/             # CSV deduplication engine & IST analytics service
│   └── main.py               # FastAPI entrypoint, CORS allowlist, and /health check
├── alembic/
│   ├── env.py                # Async migration runner
│   └── versions/             # Schema & composite index migrations
├── frontend/
│   ├── src/
│   │   ├── api/              # Axios client & typed endpoint wrappers
│   │   ├── components/       # ProtectedRoute, DashboardLayout, CsvImportModal
│   │   ├── context/          # AuthContext state provider
│   │   ├── pages/            # Login, Register, Dashboard, Transactions, Budgets, Analytics
│   │   ├── types/            # TypeScript domain interfaces
│   │   └── utils/            # Error sanitization & IST calendar helpers
│   ├── tests/                # Vitest component & IST utility tests
│   └── e2e/                  # Playwright browser test suite
├── docker/
│   ├── Dockerfile            # Development API image
│   ├── Dockerfile.e2e        # E2E API/migration image
│   ├── compose.yaml          # Development stack (PostgreSQL + migrate + API on :8000)
│   ├── compose.e2e.yaml      # Isolated E2E stack (PostgreSQL + preflight + API on :8001)
│   └── e2e_preflight.py      # Fail-closed E2E environment & DB target guard
├── docs/                     # QA audit, E2E infrastructure, and benchmark notes
├── scripts/                  # Synthetic benchmark scripts & Alembic benchmark config
├── tests/                    # Pytest unit, API, isolation, and CSV deduplication tests
├── alembic.ini
├── pytest.ini
├── requirements.txt
└── requirements-dev.txt
```

---

## Database Schema

- **`users`**: `id` (UUID PK), `username`, `email` (unique), `password_hash`, `created_at` (`timestamptz`).
- **`transactions`**: `id` (UUID PK), `user_id` (FK -> `users.id`), `amount` (`NUMERIC(12, 2)`), `transaction_type` (`income` | `expense`), `category`, `description`, `transaction_date` (`timestamptz`), `merchant`, `source` (`manual` | `csv`), `external_reference`, `created_at` (`timestamptz`).
  - **Composite Indexes:** `(user_id, transaction_date)` and `(user_id, category)`.
- **`budgets`**: `id` (UUID PK), `user_id` (FK -> `users.id`), `category`, `amount` (`NUMERIC(12, 2)`), `month` (`1–12`), `year` (`2000–2100`), `created_at` (`timestamptz`).
  - **Constraint:** Unique on `(user_id, category, month, year)`.

---

## API Endpoints

Interactive OpenAPI documentation is available at `/docs` and `/redoc`. Protected endpoints require `Authorization: Bearer <access_token>`.

### System & Auth
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Verifies database connectivity (`200` healthy / `503` unhealthy). |
| `POST` | `/auth/register` | Public | Registers a new user (`409` on duplicate email). |
| `POST` | `/auth/login` | Public | Authenticates credentials and returns a JWT bearer token. |
| `GET` | `/auth/me` | Bearer | Returns the authenticated user's profile. |

### Transactions
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/transactions/` | Bearer | Creates a manual income or expense transaction. |
| `GET` | `/transactions/` | Bearer | Paginated list (`page`, `limit`, `category`, `transaction_type`, `start_date`, `end_date`, `sort_by`). |
| `GET` | `/transactions/{id}` | Bearer | Fetches a single user-owned transaction. |
| `PUT` | `/transactions/{id}` | Bearer | Partially updates transaction fields. |
| `DELETE` | `/transactions/{id}` | Bearer | Deletes a user-owned transaction. |
| `POST` | `/transactions/import` | Bearer | Imports a Union Bank `.csv` file (max 5 MB) with row-level error reporting and duplicate detection. |

### Budgets & Analytics
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/budgets/` | Bearer | Creates a monthly category budget (`409` on duplicate period/category). |
| `GET` | `/budgets/` | Bearer | Lists budgets with optional `month` and `year` filters. |
| `GET` | `/budgets/{id}` | Bearer | Fetches a single user-owned budget. |
| `PUT` | `/budgets/{id}` | Bearer | Updates a user-owned budget. |
| `DELETE` | `/budgets/{id}` | Bearer | Deletes a user-owned budget. |
| `GET` | `/analytics/summary` | Bearer | Lifetime `total_income`, `total_expenses`, and `net_balance`. |
| `GET` | `/analytics/monthly` | Bearer | Monthly income, expenses, and balance for a given `year` in IST. |
| `GET` | `/analytics/categories` | Bearer | Expense breakdown by category for a given `month` and `year` in IST. |

---

## Quick Start (Local Development)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
Update `.env` with your generated `SECRET_KEY` and a local `POSTGRES_PASSWORD`.

### 2. Start Backend & Database (Docker Compose)
```powershell
docker compose --env-file .env -f docker/compose.yaml up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8000/health
```
*(To stop services while preserving database data: `docker compose --env-file .env -f docker/compose.yaml down`)*

### 3. Start Frontend (Vite)
```powershell
Set-Location frontend
npm ci
$env:VITE_API_BASE_URL = "http://localhost:8000"
npm run dev -- --host localhost --port 5173
```
Open `http://localhost:5173` in your browser.

---

## Running Tests

### Backend Unit & Service Tests (Pytest)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -v
```
*(Database-backed integration tests require a local PostgreSQL instance named `transaction_ledger_test` configured via `TEST_DATABASE_URL` in `.env`.)*

### Frontend Unit & IST Utility Tests (Vitest)
```powershell
Set-Location frontend
npm test
node --experimental-strip-types --test tests/istCalendar.test.ts
```

### End-to-End Browser Tests (Playwright + Isolated E2E Stack)
```powershell
# 1. Create .env.e2e from .env.e2e.example with distinct 64-char hex secrets
Copy-Item .env.e2e.example .env.e2e

# 2. Start isolated E2E stack on port 8001
docker compose --env-file .env.e2e -p transaction-ledger-e2e -f docker/compose.e2e.yaml up -d --build --wait e2e-api

# 3. Start frontend pointed at E2E API and run Playwright
Set-Location frontend
$env:VITE_API_BASE_URL = "http://localhost:8001"
npm run dev -- --host localhost --port 5173 --strictPort
npm run test:e2e -- --workers=1 --reporter=list
```