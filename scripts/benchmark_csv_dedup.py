import asyncio
import os
import statistics
import time

from datetime import datetime, time as dt_time, timedelta, timezone
from decimal import Decimal

from dotenv import load_dotenv
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.engine import make_url

from app.models.transaction import Transaction
from app.models.user import User
from app.services.csv_service import (
    generate_transaction_fingerprint,
    get_import_candidate_keys,
)

load_dotenv()

DATABASE_URL = os.getenv("BENCHMARK_DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("BENCHMARK_DATABASE_URL is not configured")

if make_url(DATABASE_URL).database != "transaction_ledger_benchmark":
    raise RuntimeError("Unsafe benchmark database")

IST = timezone(timedelta(hours=5, minutes=30))


def generate_incoming_transactions(existing):
    return [
        {
            "transaction_date": row.transaction_date,
            "amount": row.amount,
            "transaction_type": row.transaction_type,
            "description": row.description,
            "external_reference": row.external_reference,
        }
        for row in existing[:100]
    ]


async def benchmark():
    engine = create_async_engine(
        DATABASE_URL, # type: ignore
        echo=False,
        pool_pre_ping=True
    )

    SessionLocal = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    try:
        async with SessionLocal() as session:
            user_result = await session.execute(
                select(User).where(
                    User.username == "benchmark_user_1"
                )
            )
            user = user_result.scalar_one()

            base_query = select(Transaction).where(
                Transaction.user_id == user.id
            ).order_by(Transaction.transaction_date)

            result = await session.execute(base_query)
            all_existing = result.scalars().all()

            incoming = generate_incoming_transactions(all_existing)

            candidate_keys = get_import_candidate_keys(incoming)

            print(f"Incoming transactions: {len(incoming)}")
            print(f"Candidate keys: {len(candidate_keys)}")
            print(f"Existing user transactions: {len(all_existing)}")

            old_query_times = []
            old_fingerprint_times = []

            new_query_times = []
            new_fingerprint_times = []

            old_rows_count = 0
            new_rows_count = 0

            for _ in range(10):
                # OLD APPROACH
                start = time.perf_counter()

                result = await session.execute(base_query)
                old_rows = result.scalars().all()

                query_elapsed = time.perf_counter() - start
                old_query_times.append(query_elapsed * 1000)

                old_rows_count = len(old_rows)

                start = time.perf_counter()
                old_fingerprints = {
                    generate_transaction_fingerprint({
                        "transaction_date": row.transaction_date,
                        "amount": row.amount,
                        "transaction_type": row.transaction_type,
                        "description": row.description,
                        "external_reference": row.external_reference,
                    })
                    for row in old_rows
                }

                old_fingerprint_times.append(
                    (time.perf_counter() - start) * 1000
                )

                # OPTIMIZED APPROACH
                candidate_list = list(candidate_keys)
                conditions = []

                for transaction_date, amount, transaction_type in candidate_list:
                    start_date = datetime.combine(
                        transaction_date,
                        dt_time.min,
                        tzinfo=IST
                    )
                    end_date = start_date + timedelta(days=1)

                    conditions.append(
                        and_(
                            Transaction.transaction_date >= start_date,
                            Transaction.transaction_date < end_date,
                            Transaction.amount == amount,
                            Transaction.transaction_type == transaction_type
                        )
                    )

                start = time.perf_counter()

                optimized_result = await session.execute(
                    select(Transaction).where(
                        Transaction.user_id == user.id,
                        or_(*conditions)
                    )
                )

                new_rows = optimized_result.scalars().all()

                query_elapsed = time.perf_counter() - start
                new_query_times.append(query_elapsed * 1000)
                new_rows_count = len(new_rows)

                start = time.perf_counter()

                new_fingerprints = {
                    generate_transaction_fingerprint({
                        "transaction_date": row.transaction_date,
                        "amount": row.amount,
                        "transaction_type": row.transaction_type,
                        "description": row.description,
                        "external_reference": row.external_reference,
                    })
                    for row in new_rows
                }

                new_fingerprint_times.append(
                    (time.perf_counter() - start) * 1000
                )

                incoming_fingerprints = {
                    generate_transaction_fingerprint(transaction)
                    for transaction in incoming
                }

                old_matches = incoming_fingerprints.intersection(
                    old_fingerprints
                )

                new_matches = incoming_fingerprints.intersection(
                    new_fingerprints
                )

                assert old_matches == new_matches, (
                    "Old and optimized approaches detected different duplicates"
                )


            print("\n--- MEDIAN RESULTS (10 runs) ---")

            print(
                "Old query:",
                round(statistics.median(old_query_times), 3),
                "ms"
            )
            print(
                "Old fingerprint:",
                round(statistics.median(old_fingerprint_times), 3),
                "ms"
            )

            print(
                "Optimized query:",
                round(statistics.median(new_query_times), 3),
                "ms"
            )
            print(
                "Optimized fingerprint:",
                round(statistics.median(new_fingerprint_times), 3),
                "ms"
            )

            print("\n--- ROW COUNTS ---")
            print("Old rows:", old_rows_count)
            print("Optimized rows:", new_rows_count)

            print("\nFingerprint results match:", True)

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(benchmark())