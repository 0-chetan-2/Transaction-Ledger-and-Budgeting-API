# Database Performance Benchmark

## 1. Overview

This document evaluates the impact of composite database indexes on read and write performance in the Transaction Ledger and Budgeting API.

The benchmark compares PostgreSQL query execution with and without secondary indexes using a synthetic dataset.

The primary objectives are:

- Measure transaction retrieval performance.
- Evaluate category-based filtering.
- Measure monthly analytics query performance.
- Quantify index storage overhead.
- Evaluate the impact of indexes on bulk INSERT operations.

## 2. Benchmark Environment

| Parameter | Value |
|---|---|
| Database | PostgreSQL |
| Total transactions | 100,000 |
| Total users | 100 |
| Transactions per user | Approximately 1,000 |
| Categories | 10 |
| Transaction date range | January 2025 – December 2026 |
| Read benchmark repetitions | 5 per query and configuration |
| Write benchmark repetitions | 3 per configuration |
| Bulk INSERT size | 20,000 rows per run |

The benchmark was conducted using a dedicated PostgreSQL database named `transaction_ledger_benchmark`, separate from the development and test databases.

## 3. Database Indexes

Two composite indexes were evaluated.

### 3.1 User and Transaction Date Index

```sql
CREATE INDEX ix_transactions_user_date
ON transactions (user_id, transaction_date);
```

Purpose:
- Improve user-specific transaction retrieval.
- Support date-range filtering.
- Support chronological sorting.
- Optimize monthly analytics queries using user and date filters.

### 3.2 User and Category Index

```sql
CREATE INDEX ix_transactions_user_category
ON transactions (user_id, category);
```

Purpose:
- Improve user-specific category filtering.
- Support category-based transaction retrieval.
- Reduce the number of table rows examined for category queries.

## 4. Read Performance Benchmark

Three representative queries were evaluated:

1. Transaction listing: Retrieve the latest 20 transactions for a user.
2. Category filtering: Retrieve transactions belonging to a specific category for a user.
3. Monthly analytics: Aggregate income and expenses by month for a selected user and year.

### 4.1 Results

Execution times are based on the median of five measurements for each configuration.

| Query | Without Indexes (ms) | With Indexes (ms) | Speedup |
|---|---:|---:|---:|
| Transaction Listing | 7.347 | 0.178 | 41.3x |
| Category Filtering | 7.617 | 0.257 | 29.6x |
| Monthly Analytics | 9.027 | 1.346 | 6.7x |

### 4.2 Percentage Improvement

| Query | Execution Time Reduction |
|---|---:|
| Transaction Listing | 97.58% |
| Category Filtering | 96.63% |
| Monthly Analytics | 85.09% |

### 4.3 Execution Plan Observations

**Transaction Listing**

Without indexes:
- PostgreSQL performed a sequential scan.
- Approximately 100,000 records were examined.
- Matching transactions were sorted before returning the latest 20.

With indexes:
- PostgreSQL used an Index Scan Backward.
- The `ix_transactions_user_date` index supported descending date retrieval.
- The database avoided scanning the entire transaction table.

**Category Filtering**

Without indexes:
- PostgreSQL performed a sequential scan.
- Approximately 100,000 records were examined.
- Only 100 matching records were returned.

With indexes:
- PostgreSQL used a Bitmap Index Scan followed by a Bitmap Heap Scan.
- The composite index filtered using both `user_id` and `category`.

**Monthly Analytics**

Without indexes:
- PostgreSQL performed a sequential scan followed by sorting and grouping.

With indexes:
- PostgreSQL used the `ix_transactions_user_date` index.
- A Bitmap Heap Scan retrieved the matching records.
- The aggregation operated on the filtered dataset.

## 5. Index Storage Overhead

Index storage was measured using PostgreSQL's relation-size functions.

### 5.1 Individual Index Sizes

| Index | Storage |
|---|---:|
| Primary Key (`transactions_pkey`) | 6,280 KB |
| User and Date Index | 3,992 KB |
| User and Category Index | 744 KB |
| Total | Approximately 11 MB |

The two secondary indexes occupy approximately 4.7 MB.

### 5.2 Overall Storage

| Component | Size |
|---|---:|
| Transaction Table | 32 MB |
| All Indexes | 11 MB |
| Total Database Footprint | 43 MB |

The secondary indexes add approximately 14.7% of the transaction table's reported size.

## 6. Write Performance Benchmark

Bulk INSERT operations were evaluated to understand the write overhead introduced by maintaining secondary indexes.

Two configurations were compared:

- Table without secondary indexes.
- Table with both secondary indexes.

Each test inserted 20,000 synthetic transactions.

### 6.1 Results

Execution times are based on three measurements per configuration.

| Run | Without Secondary Indexes (ms) | With Secondary Indexes (ms) |
|---|---:|---:|
| 1 | 133.429 | 336.610 |
| 2 | 142.712 | 394.153 |
| 3 | 162.254 | 653.528 |
| Average | 146.132 | 461.430 |
| Median | 142.712 | 394.153 |

### 6.2 Write Performance Observations

Based on median execution times:

- Indexed insertion took approximately 2.76 times longer.
- Execution time increased by approximately 176.2%.
- Additional index maintenance introduced write overhead.
- Indexed insertion involved more shared buffer activity.

The results demonstrate the trade-off between read optimization and write performance.

The third indexed run showed considerably higher execution time than the first two runs. Therefore, the measured overhead should be treated as an observed result rather than a stable production estimate.

## 7. Key Findings

The benchmark demonstrated the following:

1. Composite indexes significantly improved user-specific transaction retrieval.
2. The user-date index supported backward index scans for descending transaction ordering.
3. The user-category index improved category-based filtering.
4. Date-range filtering benefited from the composite user-date index.
5. Secondary indexes introduced additional storage requirements.
6. Maintaining indexes increased bulk INSERT execution time.
7. PostgreSQL selected different execution plans depending on the availability of indexes and query structure.

## 8. Engineering Decisions

Based on the benchmark results, the project retains the following indexes:

```sql
CREATE INDEX ix_transactions_user_date
ON transactions (user_id, transaction_date);

CREATE INDEX ix_transactions_user_category
ON transactions (user_id, category);
```

These indexes were selected because transaction retrieval, date filtering, and category filtering are important operations in the application's workload.

The additional write cost is an accepted trade-off for improving frequently used read operations.

Indexes should be reviewed as the application grows and actual query workloads become available.

## 9. Benchmark Limitations

The results should be interpreted within the context of the benchmark environment.

- The dataset consists of synthetic transactions.
- Testing was performed on a local PostgreSQL environment.
- Read benchmarks used five executions per query and configuration.
- Write benchmarks used three executions per configuration.
- Database cache and system load may influence execution times.
- The INSERT benchmark uses bulk SQL operations rather than individual FastAPI requests.
- Results may differ under concurrent workloads and production traffic.
- The benchmark does not establish production throughput or latency guarantees.

Further testing with larger datasets, concurrent users, and realistic application traffic would provide additional insight.

## CSV Deduplication Query Optimization

### Benchmark setup

- Benchmark database: `transaction_ledger_benchmark`
- Existing transactions for benchmark user: 1,000
- Incoming transactions: 100
- Candidate keys: 100
- Runs: 10
- Measurement: median query and fingerprint-processing time

### Results

| Metric | Original approach | Optimized approach |
|---|---:|---:|
| Database query | 13.233 ms | 7.873 ms |
| Fingerprint processing | 4.911 ms | 0.440 ms |
| Existing rows processed | 1,000 | 100 |
| Combined time | 18.144 ms | 8.313 ms |

### Improvements

- Combined query and fingerprint time decreased by approximately 54.2%.
- Database query time decreased by approximately 40.5%.
- Fingerprint processing time decreased by approximately 91%.
- Candidate filtering reduced the existing records processed from 1,000 to 100.
- Duplicate detection correctness was verified against the original approach.

### Implementation

The optimized import workflow:

1. Generates candidate keys using transaction date, amount, and transaction type.
2. Acquires a transaction-scoped PostgreSQL advisory lock.
3. Queries existing records in batches of candidate keys.
4. Calculates full fingerprints for the candidate records.
5. Performs exact duplicate filtering before insertion.

### Limitations

These are local synthetic benchmark results using a warm database cache and 10 runs. They do not represent production performance guarantees.

The benchmark excludes CSV parsing, lock acquisition, insertion, and transaction commit time.

## 10. Conclusion

The benchmark demonstrates that carefully selected composite indexes can substantially improve database read performance.

The user-date and user-category indexes reduced execution time across all three tested read workloads.

However, these improvements introduce additional storage requirements and write-maintenance overhead.

The project adopts these indexes as a deliberate performance optimization based on its expected transaction retrieval and analytics workload.

The benchmark provides measurable evidence of database optimization decisions and demonstrates practical understanding of PostgreSQL indexing, query execution plans, storage overhead, and read-write performance trade-offs.