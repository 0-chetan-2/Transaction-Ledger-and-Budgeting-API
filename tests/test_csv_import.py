import asyncio

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from datetime import datetime, timezone
from decimal import Decimal
from app.main import app
from app.db.session import get_db
from app.models.transaction import Transaction
from app.core.security import create_access_token
from tests.test_csv_import_api import SAMPLE_CSV


@pytest.mark.asyncio
async def test_concurrent_csv_uploads_are_idempotent(
    test_engine,
    test_user
):
    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    # Give every HTTP request its own database session.
    async def override_get_db():
        async with TestSessionLocal() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    token = create_access_token({"sub": str(test_user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    csv_bytes = SAMPLE_CSV.encode("utf-8")

    transport = ASGITransport(app=app)

    try:
        async with (
            AsyncClient(
                transport=transport,
                base_url="http://test"
            ) as client_a,
            AsyncClient(
                transport=transport,
                base_url="http://test"
            ) as client_b
        ):
            async def upload(client):
                return await client.post(
                    "/transactions/import",
                    headers=headers,
                    files={
                        "file": (
                            "concurrent.csv",
                            csv_bytes,
                            "text/csv"
                        )
                    }
                )

            response_a, response_b = await asyncio.gather(
                upload(client_a),
                upload(client_b)
            )

        assert response_a.status_code == 200
        assert response_b.status_code == 200

        data_a = response_a.json()
        data_b = response_b.json()

        # Exactly one request should insert the three unique transactions.
        assert sorted([
            data_a["inserted_count"],
            data_b["inserted_count"]
        ]) == [0, 3]

        # Each upload contains one duplicate within the CSV.
        # The second upload additionally detects the three existing records.
        assert sorted([
            data_a["duplicate_count"],
            data_b["duplicate_count"]
        ]) == [1, 4]

        # Verify the final database state using an independent session.
        async with TestSessionLocal() as verification_session:
            result = await verification_session.execute(
                select(func.count(Transaction.id)).where(
                    Transaction.user_id == test_user.id
                )
            )

            assert result.scalar_one() == 3

    finally:
        # Restore the previous dependency override.
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override


@pytest.mark.asyncio
async def test_csv_duplicate_at_ist_midnight(
    client,
    auth_headers,
    test_db,
    test_user
):
    transaction = Transaction(
        user_id=test_user.id,
        amount=Decimal("850.00"),
        transaction_type="expense",
        category="Uncategorized",
        description="UPI/P2P/GOOGLE PAY",
        transaction_date=datetime(
            2026, 10, 7, 18, 30, 0,
            tzinfo=timezone.utc
        ),
        merchant=None,
        source="csv",
        external_reference=None
    )

    test_db.add(transaction)
    await test_db.commit()

    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-08,2026-10-08,UPI/P2P/GOOGLE PAY,,850.00,,45000.00,HYDERABAD
"""

    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "timezone_test.csv",
                csv_content.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["inserted_count"] == 0
    assert data["duplicate_count"] == 1

@pytest.mark.asyncio
async def test_csv_does_not_match_previous_ist_date(
    client,
    auth_headers,
    test_db,
    test_user
):
    transaction = Transaction(
        user_id=test_user.id,
        amount=Decimal("850.00"),
        transaction_type="expense",
        category="Uncategorized",
        description="UPI/P2P/GOOGLE PAY",
        transaction_date=datetime(
            2026, 10, 7, 18, 29, 59,
            tzinfo=timezone.utc
        ),
        merchant=None,
        source="csv",
        external_reference=None
    )

    test_db.add(transaction)
    await test_db.commit()

    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-08,2026-10-08,UPI/P2P/GOOGLE PAY,,850.00,,45000.00,HYDERABAD
"""

    response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "timezone_test.csv",
                csv_content.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["inserted_count"] == 1
    assert data["duplicate_count"] == 0