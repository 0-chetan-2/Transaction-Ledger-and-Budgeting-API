# Transaction Ledger and Budgeting API

## 1. Project Overview

### Problem Statement
People often have financial transactions spread across bank statements and UPI payment records. They need a centralized system to organize transactions, track spending, manage budgets, and identify recurring payments.

### Proposed Solution
Develop a REST API using FastAPI that allows users to upload transaction records, manage their financial data, create budgets, and generate spending summaries.

The application will support multiple users, with each user having access only to their own financial records.

---

## 2. Functional Requirements

These are the features your application must implement.

| ID | Requirement | Description |
| :--- | :--- | :--- |
| **FR-01** | User registration | Register new users |
| **FR-02** | Authentication | Login using email and password |
| **FR-03** | Transaction creation | Add individual transactions |
| **FR-04** | Transaction retrieval | Retrieve transactions with pagination |
| **FR-05** | Transaction filtering | Filter by date, category, and transaction type |
| **FR-06** | CSV ingestion | Upload bank statement CSV files |
| **FR-07** | Data validation | Validate uploaded transaction records |
| **FR-08** | Duplicate prevention | Prevent duplicate ingestion |
| **FR-09** | Budget management | Create and manage monthly budgets |
| **FR-10** | Spending analytics | Generate monthly and category-wise summaries |
| **FR-11** | Recurring detection | Identify recurring payments |

> **Note:** These are the complete functional requirements for this project. Don't introduce additional features during implementation.

---

## 3. Non-Functional Requirements

These define how reliably the application should operate.

| ID | Requirement | Expected Behavior |
| :--- | :--- | :--- |
| **NFR-01** | Data integrity | Financial records must remain consistent |
| **NFR-02** | Precision | Use `Decimal` and PostgreSQL `NUMERIC` |
| **NFR-03** | Security | Passwords must be securely hashed |
| **NFR-04** | Authorization | Users must not access other users' records |
| **NFR-05** | Idempotency | Re-uploading the same statement must not duplicate transactions |
| **NFR-06** | Performance | Efficient database queries and indexing |
| **NFR-07** | Reliability | Database transactions must handle failures safely |
| **NFR-08** | Maintainability | Modular application architecture |

> **Important:** Never use Python floating-point values for storing or calculating financial amounts. Use `Decimal`.

---

## 4. API Specification

Design these endpoints before implementing them.

### Authentication
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/auth/register` | Register user |
| `POST` | `/auth/login` | Authenticate user |
| `GET` | `/auth/me` | Get authenticated user |

### Transactions
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/transactions` | Create transaction |
| `GET` | `/transactions` | List transactions |
| `GET` | `/transactions/{id}` | Retrieve transaction |
| `PUT` | `/transactions/{id}` | Update transaction |
| `DELETE` | `/transactions/{id}` | Delete transaction |

The list endpoint should support:
- Pagination using `skip` and `limit`.
- Filtering by category.
- Filtering by transaction type.
- Filtering by date range.

### CSV Ingestion
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/transactions/import` | Upload and ingest CSV |

### Budgets
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/budgets` | Create budget |
| `GET` | `/budgets` | List budgets |
| `GET` | `/budgets/{id}` | Retrieve budget |
| `PUT` | `/budgets/{id}` | Update budget |
| `DELETE` | `/budgets/{id}` | Delete budget |

### Analytics
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/analytics/monthly` | Monthly spending summary |
| `GET` | `/analytics/categories` | Category-wise spending |

### Recurring Payments
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/transactions/recurring` | Identify recurring payments |

> **Note:** You don't need to implement these endpoints now. This is their initial API contract.

---

## 5. Database Schema Design

Use PostgreSQL with SQLAlchemy 2.0. We will start with three main tables.

### Users
| Column | Type | Constraint |
| :--- | :--- | :--- |
| `id` | UUID | Primary key |
| `username` | VARCHAR(100) | NOT NULL |
| `email` | VARCHAR(255) | UNIQUE, NOT NULL |
| `password_hash` | VARCHAR(255) | NOT NULL |
| `created_at` | TIMESTAMP | NOT NULL |

### Transactions
| Column | Type | Constraint |
| :--- | :--- | :--- |
| `id` | UUID | Primary key |
| `user_id` | UUID | Foreign key → `users.id` |
| `amount` | NUMERIC(12,2) | NOT NULL |
| `transaction_type` | VARCHAR(20) | NOT NULL |
| `category` | VARCHAR(100) | NOT NULL |
| `description` | TEXT | Nullable |
| `transaction_date` | TIMESTAMP | NOT NULL |
| `merchant` | VARCHAR(255) | Nullable |
| `source` | VARCHAR(50) | NOT NULL |
| `external_reference` | VARCHAR(255) | Nullable |
| `created_at` | TIMESTAMP | NOT NULL |

**Transaction types:**
- `income`
- `expense`

**Transaction sources:**
- `manual`
- `csv`

### Budgets
| Column | Type | Constraint |
| :--- | :--- | :--- |
| `id` | UUID | Primary key |
| `user_id` | UUID | Foreign key → `users.id` |
| `category` | VARCHAR(100) | NOT NULL |
| `amount` | NUMERIC(12,2) | NOT NULL |
| `month` | INTEGER | NOT NULL |
| `year` | INTEGER | NOT NULL |
| `created_at` | TIMESTAMP | NOT NULL |

> **Constraint:** Budget uniqueness should be enforced for a `(user_id, category, month, year)` combination.