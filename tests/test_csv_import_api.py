
import pytest
from sqlalchemy import select, func
from decimal import Decimal
from datetime import datetime, timedelta, timezone

import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from app.models.transaction import Transaction
from app.models.user import User
from app.core.security import create_access_token


SAMPLE_CSV = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-07,2026-10-07,UPI/P2P/GOOGLE PAY,,850.00,,45000.00,HYDERABAD
2026-10-08,2026-10-08,NEFT/FREELANCE PAYMENT,,,12500.00,57500.00,HYDERABAD
2026-10-09,2026-10-09,UPI/FOOD/SWIGGY,,420.00,,57080.00,HYDERABAD
2026-10-09,2026-10-09,UPI/FOOD/SWIGGY,,420.00,,57080.00,HYDERABAD
"""


@pytest.mark.asyncio
async def test_csv_upload_success(client, auth_headers, test_db):
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "test.csv",
                SAMPLE_CSV.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_rows"] == 4
    assert data["successful_count"] == 4
    assert data["rejected_count"] == 0
    assert data["inserted_count"] == 3
    assert data["duplicate_count"] == 1

    result = await test_db.execute(
        select(func.count(Transaction.id))
    )

    assert result.scalar_one() == 3


@pytest.mark.asyncio
async def test_reupload_same_csv(client, auth_headers, test_db):
    first_response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "test.csv",
                SAMPLE_CSV.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert first_response.status_code == 200
    assert first_response.json()["inserted_count"] == 3

    second_response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "test.csv",
                SAMPLE_CSV.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert second_response.status_code == 200

    data = second_response.json()

    assert data["inserted_count"] == 0
    assert data["duplicate_count"] == 4

    result = await test_db.execute(
        select(func.count(Transaction.id))
    )

    assert result.scalar_one() == 3


@pytest.mark.asyncio
async def test_csv_upload_without_authentication(client):
    response = await client.post(
        "/transactions/import",
        files={
            "file": (
                "test.csv",
                SAMPLE_CSV.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 401



@pytest.mark.asyncio
async def test_csv_upload_with_invalid_rows(
    client,
    auth_headers,
    test_db
):
    mixed_csv = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-11,2026-10-11,UPI/P2P/GOOGLE PAY,,850.00,,45000.00,HYDERABAD
2026-10-12,2026-10-12,INVALID TRANSACTION,,,-500.00,44500.00,HYDERABAD
2026-10-13,2026-10-13,UPI/FOOD/SWIGGY,,420.00,,44080.00,HYDERABAD
"""

    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "mixed.csv",
                mixed_csv.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_rows"] == 3
    assert data["successful_count"] == 2
    assert data["rejected_count"] == 1
    assert data["inserted_count"] == 2
    assert len(data["rejected_rows"]) == 1
    assert data["rejected_rows"] == [
        {
            "row_number": 3,
            "reason": "Credit (Cr) must contain a positive amount",
        }
    ]

    result = await test_db.execute(
        select(func.count(Transaction.id))
    )

    assert result.scalar_one() == 2


@pytest.mark.asyncio
async def test_csv_upload_rejects_empty_file(client, auth_headers):
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Uploaded file is empty"}


@pytest.mark.asyncio
async def test_csv_upload_rejects_non_utf8_content(client, auth_headers):
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={"file": ("invalid.csv", b"\xff\xfe", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Invalid file encoding. Please upload a UTF-8 CSV file"
    }


@pytest.mark.asyncio
async def test_header_only_csv_returns_zero_counts_and_persists_nothing(
    client, auth_headers, test_db, test_user
):
    header_only_csv = SAMPLE_CSV.splitlines()[0]
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "header-only.csv",
                header_only_csv.encode("utf-8"),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "filename": "header-only.csv",
        "user_id": str(test_user.id),
        "total_rows": 0,
        "successful_count": 0,
        "rejected_count": 0,
        "inserted_count": 0,
        "duplicate_count": 0,
        "rejected_rows": [],
    }
    result = await test_db.execute(select(func.count(Transaction.id)))
    assert result.scalar_one() == 0


@pytest.mark.asyncio
async def test_imported_debit_and_credit_preserve_contract_fields(
    client, auth_headers, test_db, test_user
):
    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2024-02-29,2024-02-29,  debit purchase  ,CHEQUE-001,12.34,,100.00,HYDERABAD
2024-03-01,2024-03-01,  credit refund  ,REF-002,,123.45,223.45,HYDERABAD
"""
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={"file": ("fields.csv", csv_content.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["inserted_count"] == 2
    result = await test_db.execute(
        select(Transaction)
        .where(Transaction.user_id == test_user.id)
        .order_by(Transaction.transaction_date)
    )
    transactions = result.scalars().all()

    assert [transaction.amount for transaction in transactions] == [
        Decimal("12.34"),
        Decimal("123.45"),
    ]
    assert [transaction.transaction_type for transaction in transactions] == [
        "expense",
        "income",
    ]
    assert [transaction.description for transaction in transactions] == [
        "debit purchase",
        "credit refund",
    ]
    for transaction in transactions:
        assert transaction.category == "Uncategorized"
        assert transaction.source == "csv"
        assert transaction.merchant is None
    assert [transaction.external_reference for transaction in transactions] == [
        "CHEQUE-001",
        "REF-002",
    ]


@pytest.mark.asyncio
async def test_december_31_csv_import_keeps_ist_instant_and_year_analytics(
    client, auth_headers, test_db, test_user
):
    csv_content = (
        "Date,Transaction Date,Description / Particulars,Cheque No,"
        "Debit (Dr),Credit (Cr),Balance,Branch\n"
        "2025-12-31,2025-12-31,Year-end expense,IST-YEAR-END,10.25,,100.00,HYDERABAD\n"
    )
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={"file": ("year-end.csv", csv_content.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["inserted_count"] == 1

    result = await test_db.execute(
        select(Transaction).where(
            Transaction.user_id == test_user.id,
            Transaction.external_reference == "IST-YEAR-END",
        )
    )
    imported = result.scalar_one()
    ist = timezone(timedelta(hours=5, minutes=30))
    assert imported.transaction_date == datetime(2025, 12, 31, tzinfo=ist)

    monthly = await client.get(
        "/analytics/monthly",
        params={"year": 2025},
        headers=auth_headers,
    )
    categories = await client.get(
        "/analytics/categories",
        params={"month": 12, "year": 2025},
        headers=auth_headers,
    )

    assert monthly.status_code == categories.status_code == 200
    december = next(item for item in monthly.json()["months"] if item["month"] == 12)
    assert Decimal(december["expenses"]) == Decimal("10.25")
    assert categories.json()["categories"] == [
        {"category": "Uncategorized", "total": "10.25"}
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        pytest.param("Original purchase", "Updated purchase", id="description"),
        pytest.param("CHEQUE-001", "CHEQUE-002", id="cheque-reference"),
    ],
)
async def test_changed_fingerprint_field_is_imported_as_new_transaction(
    client, auth_headers, test_db, test_user, field, replacement
):
    header = SAMPLE_CSV.splitlines()[0]

    def csv_with(value):
        return (
            f"{header}\n"
            f"2026-10-07,2026-10-07,Original purchase,CHEQUE-001,"
            f"850.00,,45000.00,HYDERABAD\n"
        ).replace(field, value)

    first_response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": ("first.csv", csv_with(field).encode("utf-8"), "text/csv")
        },
    )
    assert first_response.status_code == 200
    assert first_response.json()["inserted_count"] == 1

    second_response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "changed.csv",
                csv_with(replacement).encode("utf-8"),
                "text/csv",
            )
        },
    )

    assert second_response.status_code == 200
    assert second_response.json()["inserted_count"] == 1
    assert second_response.json()["duplicate_count"] == 0
    result = await test_db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == test_user.id
        )
    )
    assert result.scalar_one() == 2

@pytest.mark.asyncio
async def test_duplicate_detection_is_user_specific(
    client,
    test_db
):
    user_a = User(
        username="user_a",
        email="user_a@example.com",
        password_hash="test-hash"
    )

    user_b = User(
        username="user_b",
        email="user_b@example.com",
        password_hash="test-hash"
    )

    test_db.add_all([user_a, user_b])
    await test_db.commit()
    await test_db.refresh(user_a)
    await test_db.refresh(user_b)

    token_a = create_access_token({"sub": str(user_a.id)})
    token_b = create_access_token({"sub": str(user_b.id)})

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    files = {
        "file": (
            "test.csv",
            SAMPLE_CSV.encode("utf-8"),
            "text/csv"
        )
    }

    response_a = await client.post(
        "/transactions/import",
        headers=headers_a,
        files=files
    )

    assert response_a.status_code == 200
    assert response_a.json()["inserted_count"] == 3

    response_b = await client.post(
        "/transactions/import",
        headers=headers_b,
        files=files
    )

    assert response_b.status_code == 200
    assert response_b.json()["inserted_count"] == 3
    assert response_b.json()["duplicate_count"] == 1

    result = await test_db.execute(
        select(
            Transaction.user_id,
            func.count(Transaction.id)
        ).group_by(Transaction.user_id)
    )

    counts = {
        user_id: count
        for user_id, count in result.all()
    }

    assert counts[user_a.id] == 3
    assert counts[user_b.id] == 3


@pytest.mark.asyncio
async def test_csv_upload_rejects_non_csv_file(client, auth_headers):
    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "statement.txt",
                b"This is not a CSV file",
                "text/plain"
            )
        }
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_csv_upload_rejects_missing_columns(client, auth_headers):
    invalid_csv = """Date,Description
2026-10-15,UPI PAYMENT
"""

    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "invalid.csv",
                invalid_csv.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 400

@pytest.mark.asyncio
async def test_csv_upload_rejects_oversized_file(
    client,
    auth_headers
):
    oversized_content = b"a" * (5 * 1024 * 1024 + 1)

    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "large.csv",
                oversized_content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 413
    
    
    

@pytest.mark.asyncio
async def test_user_advisory_lock_serializes_imports(test_engine):
    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    user_id = "concurrency-test-user"

    lock_statement = text(
        "SELECT pg_advisory_xact_lock("
        "hashtextextended(:user_id, 0))"
    )

    async with TestSessionLocal() as session_a:
        async with TestSessionLocal() as session_b:

            # Session A acquires the lock.
            await session_a.execute(
                lock_statement,
                {"user_id": user_id}
            )

            # Session B attempts to acquire the same lock.
            async def acquire_lock_b():
                await session_b.execute(
                    lock_statement,
                    {"user_id": user_id}
                )

            task_b = asyncio.create_task(acquire_lock_b())

            # Give Session B time to reach the lock.
            done, pending = await asyncio.wait(
                {task_b},
                timeout=0.2
            )

            # Session B must still be waiting.
            assert not done, "Session B acquired the lock too early"

            # Session A commits and releases its lock.
            await session_a.commit()

            # Session B should now acquire the lock.
            await asyncio.wait_for(task_b, timeout=5)

            await session_b.commit()

            assert task_b.done()
            assert task_b.exception() is None
