# Transaction Ledger and Budgeting API

A backend-focused personal finance management REST API built with **FastAPI, PostgreSQL, SQLAlchemy 2.0, and Docker**. The application supports transaction management, bank statement ingestion, monthly budgeting, and financial analytics.

## 1. Overview

### Problem Statement

Financial transactions are often distributed across bank statements and UPI payment records. Managing these records manually makes it difficult to track spending, maintain budgets, and understand financial activity.

### Solution

Transaction Ledger and Budgeting API provides a centralized backend for managing financial records. Users can register, authenticate, upload bank statement CSV files, manage transactions and budgets, and retrieve financial summaries.

The application follows a multi-user architecture in which each user can access only their own financial records.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| API Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.0 |
| Database Driver | asyncpg |
| Migrations | Alembic |
| Data Validation | Pydantic v2 |
| Authentication | JWT |
| Password Hashing | Argon2 |
| Containerization | Docker |
| Service Orchestration | Docker Compose |
| Testing | Pytest |

## 3. Implemented Features

### Authentication and Authorization
- User registration and login.
- Secure password hashing using Argon2.
- JWT-based authentication.
- Authenticated user information endpoint.
- User-level data isolation.

### Transaction Management
- Create, retrieve, update, and delete transactions.
- Paginated transaction listing.
- Filtering by category, transaction type, and date range.
- Exact financial amount handling using Python `Decimal` and PostgreSQL `NUMERIC`.

### CSV Transaction Ingestion
- Import bank statement CSV files.
- Validate and process individual transaction records.
- Report rejected records while importing valid records.
- Detect duplicate transactions using transaction fingerprints.
- Prevent duplicate imports across repeated and concurrent uploads.
- Optimize duplicate candidate retrieval using batched database queries.

### Budget Management
- Create, retrieve, update, and delete monthly budgets.
- Enforce budget uniqueness for each user, category, month, and year.

### Financial Analytics
- Monthly income and expense summaries.
- Monthly balance calculation.
- Category-wise expense aggregation.
- Financial summary endpoint.

### Performance and Reliability
- Composite database indexes for transaction retrieval.
- Async database sessions.
- Transaction rollback handling.
- Database connection cleanup through FastAPI lifespan management.
- Health check endpoint.
- Automated database migrations through Docker Compose.

### Planned Functionality
- Recurring payment detection is part of the initial project requirements but is not yet included in the implemented feature set.

## 4. Architecture

```text
                    Client
                      |
                      v
               FastAPI Application
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
       Auth       Transactions   Budgets
          |           |           |
          +-----------+-----------+
                      |
                      v
                 Services
                      |
                      v
              SQLAlchemy 2.0
                Async ORM
                      |
                      v
                 PostgreSQL
```

### Docker Deployment Architecture

```text
                 Docker Compose
                       |
          +------------+------------+
          |            |            |
          v            v            v
       PostgreSQL   Migration     FastAPI
        Database     Service       API
          |            |            |
          |            |            |
          +------------+------------+
                       |
                 Persistent Volume
```

The migration service waits for PostgreSQL to become healthy, applies pending Alembic migrations, and allows the API service to start only after migrations complete successfully.

## 5. Database Design

The application uses PostgreSQL with SQLAlchemy 2.0.

### Users

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| username | VARCHAR(100) | Username |
| email | VARCHAR(255) | Unique email |
| password_hash | VARCHAR(255) | Hashed password |
| created_at | TIMESTAMP | Account creation time |

### Transactions

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | User foreign key |
| amount | NUMERIC(12,2) | Transaction amount |
| transaction_type | VARCHAR | Income or expense |
| category | VARCHAR(100) | Transaction category |
| description | TEXT | Transaction description |
| transaction_date | TIMESTAMP | Transaction date |
| merchant | VARCHAR(255) | Merchant |
| source | VARCHAR(50) | Manual or CSV |
| external_reference | VARCHAR(255) | External transaction reference |
| created_at | TIMESTAMP | Record creation time |

### Budgets

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | User foreign key |
| category | VARCHAR(100) | Budget category |
| amount | NUMERIC(12,2) | Budget amount |
| month | INTEGER | Budget month |
| year | INTEGER | Budget year |
| created_at | TIMESTAMP | Record creation time |

**Database constraint:** A unique constraint prevents multiple budgets for the same user, category, month, and year.

## 6. API Endpoints

All protected endpoints require authentication.

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a user |
| POST | `/auth/login` | Authenticate a user |
| GET | `/auth/me` | Retrieve authenticated user |

### Transactions

| Method | Endpoint | Description |
|---|---|---|
| POST | `/transactions` | Create a transaction |
| GET | `/transactions` | List transactions |
| GET | `/transactions/{id}` | Retrieve a transaction |
| PUT | `/transactions/{id}` | Update a transaction |
| DELETE | `/transactions/{id}` | Delete a transaction |
| POST | `/transactions/import` | Import CSV transactions |

Transaction listing supports pagination and filtering by category, transaction type, and date range.

### Budgets

| Method | Endpoint | Description |
|---|---|---|
| POST | `/budgets` | Create a budget |
| GET | `/budgets` | List budgets |
| GET | `/budgets/{id}` | Retrieve a budget |
| PUT | `/budgets/{id}` | Update a budget |
| DELETE | `/budgets/{id}` | Delete a budget |

### Analytics

| Method | Endpoint | Description |
|---|---|---|
| GET | `/analytics/monthly` | Monthly financial analytics |
| GET | `/analytics/categories` | Category-wise expense analytics |
| GET | `/analytics/summary` | Financial summary |

### System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application health check |

Interactive API documentation is available through Swagger UI at `/docs`.

## 7. Performance Optimization

Database indexes were introduced to improve transaction retrieval and analytical queries.

### Database Indexes

| Index | Columns |
|---|---|
| `ix_transactions_user_date` | `(user_id, transaction_date)` |
| `ix_transactions_user_category` | `(user_id, category)` |

### Query Benchmark Results

Benchmarks were conducted using a synthetic dataset containing 100,000 transactions across 100 users.

| Operation | Before | After | Improvement |
|---|---:|---:|---:|
| Transaction listing | 7.347 ms | 0.178 ms | 41.3x |
| Category filtering | 7.617 ms | 0.257 ms | 29.6x |
| Monthly analytics | 9.027 ms | 1.346 ms | 6.7x |

### CSV Deduplication Optimization

A benchmark comparing the original and optimized duplicate-detection process showed:

| Metric | Original | Optimized |
|---|---:|---:|
| Database query | 13.233 ms | 7.873 ms |
| Fingerprint processing | 4.911 ms | 0.440 ms |
| Combined time | 18.144 ms | 8.313 ms |

**Result:** Approximately 54.2% reduction in combined query and fingerprint-processing time in this benchmark.

These are local synthetic benchmark results, not production workload guarantees. Additional details and methodology are documented in `docs/performance-benchmark.md`.

## 8. Reliability and Data Integrity

Several safeguards were implemented to protect financial records:

- `Decimal` and PostgreSQL `NUMERIC` for financial precision.
- User ownership checks for transaction and budget operations.
- Database transactions and rollback handling.
- Duplicate detection during CSV ingestion.
- PostgreSQL advisory locking to serialize concurrent imports for the same user.
- Database indexes for frequently queried transaction fields.
- Async SQLAlchemy session management.

## 9. Project Structure

```text
transaction-ledger/
│
├── app/
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── dependencies.py
│   │
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   │
│   ├── models/
│   │   ├── user.py
│   │   ├── transaction.py
│   │   └── budget.py
│   │
│   ├── routers/
│   │   ├── auth.py
│   │   ├── transactions.py
│   │   ├── budgets.py
│   │   └── analytics.py
│   │
│   ├── schemas/
│   ├── services/
│   └── main.py
│
├── alembic/
│   └── versions/
│
├── tests/
├── docs/
│   └── performance-benchmark.md
│
├── Dockerfile
├── compose.yaml
├── .dockerignore
├── .env.example
├── alembic.ini
├── requirements.txt
└── README.md
```

## 10. Local Development Setup

### Prerequisites

- Python 3.12
- PostgreSQL
- Git

### Clone the Repository

```bash
git clone <your-repository-url>
cd transaction-ledger
```

### Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it:

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment Variables

Create a `.env` file based on `.env.example`.

Configure:

```env
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/transaction_ledger
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Use your own strong secret key and database credentials. Do not commit `.env` to Git.

### Run Database Migrations

```bash
alembic upgrade head
```

### Start the API

```bash
uvicorn app.main:app --reload
```

API: `http://localhost:8000`

Swagger UI: `http://localhost:8000/docs`

## 11. Docker Setup

### Prerequisites

- Docker Desktop
- Docker Compose

### Configure Environment Variables

Ensure the project root contains a `.env` file with:

```env
POSTGRES_PASSWORD=your_database_password
SECRET_KEY=your_secret_key
```

The Compose configuration supplies the remaining database and authentication settings.

### Build and Start Services

```bash
docker compose up -d --build
```

Docker Compose starts the following services:

| Service | Responsibility |
|---|---|
| `db` | PostgreSQL database |
| `migrate` | Applies Alembic migrations |
| `api` | Runs the FastAPI application |

### Verify Running Services

```bash
docker compose ps
```

### View Application Logs

```bash
docker compose logs api
```

Migration logs:

```bash
docker compose logs migrate
```

Database logs:

```bash
docker compose logs db
```

### Access the API

- API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### Database Inspection

```bash
docker compose exec db psql -U postgres -d transaction_ledger
```

List database tables:

```sql
\dt
```

Check the current Alembic revision:

```bash
docker compose exec api alembic current
```

### Stop Services

```bash
docker compose down
```

This preserves the PostgreSQL named volume.

**Important:** Avoid `docker compose down -v` unless you intentionally want to delete the persistent database volume and its stored data.

## 12. Testing

Run the test suite locally:

```bash
pytest
```

The backend test suite has previously passed:

**60 tests passed.**

Coverage includes authentication, transaction operations, CSV ingestion, duplicate detection, user isolation, concurrent imports, analytics, and database failure handling.

## 13. Engineering Decisions

| Challenge | Implementation |
|---|---|
| Financial precision | `Decimal` and PostgreSQL `NUMERIC` |
| Duplicate CSV imports | Transaction fingerprints |
| Concurrent CSV uploads | PostgreSQL advisory locks |
| Query performance | Composite indexes |
| Database consistency | Transactions and rollback handling |
| Authentication | JWT and Argon2 |
| Multi-user isolation | Ownership-based query filtering |
| Database schema changes | Alembic migrations |
| Deployment consistency | Docker and Docker Compose |

## 14. Future Scope

- Recurring payment detection.
- React and TypeScript frontend.
- Cloud deployment.

---

**Project Focus:** Backend Engineering · REST API Development · Database Design · Financial Data Integrity · Performance Optimization · Containerization