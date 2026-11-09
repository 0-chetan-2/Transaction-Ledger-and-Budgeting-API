
import pytest

from sqlalchemy import event, select, func
from sqlalchemy.exc import SQLAlchemyError

from app.models.transaction import Transaction


@pytest.mark.asyncio
async def test_transaction_commit_failure_rolls_back_and_recovers(
    client,
    test_db,
    auth_headers,
    test_user
):
    # Capture the ID before rollback can expire the ORM object.
    user_id = test_user.id

    def simulate_database_failure(
        session,
        flush_context,
        instances
    ):
        raise SQLAlchemyError("Simulated database failure")

    event.listen(
        test_db.sync_session,
        "before_flush",
        simulate_database_failure
    )

    try:
        response = await client.post(
            "/transactions/",
            headers=auth_headers,
            json={
                "amount": "850.00",
                "transaction_type": "expense",
                "category": "Food",
                "description": "Test transaction",
                "transaction_date": "2026-10-08T12:00:00+05:30",
                "merchant": "Test Merchant"
            }
        )
    finally:
        event.remove(
            test_db.sync_session,
            "before_flush",
            simulate_database_failure
        )

    # Verify failure response.
    assert response.status_code == 500

    # Verify rollback: no transaction was persisted.
    result = await test_db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == user_id
        )
    )

    assert result.scalar_one() == 0

    # Retry after removing the simulated failure.
    retry_response = await client.post(
        "/transactions/",
        headers=auth_headers,
        json={
            "amount": "850.00",
            "transaction_type": "expense",
            "category": "Food",
            "description": "Recovery transaction",
            "transaction_date": "2026-10-08T12:00:00+05:30",
            "merchant": "Test Merchant"
        }
    )

    assert retry_response.status_code == 201

    # Verify exactly one transaction exists.
    result = await test_db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == user_id
        )
    )

    assert result.scalar_one() == 1


@pytest.mark.asyncio
async def test_csv_import_failure_rolls_back_all_transactions(
    client,
    test_db,
    auth_headers,
    test_user
):
    user_id = test_user.id

    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-07,2026-10-07,UPI/P2P/GOOGLE PAY,,850.00,,45000.00,HYDERABAD
2026-10-08,2026-10-08,NEFT/FREELANCE PAYMENT,,,12500.00,57500.00,HYDERABAD
2026-10-09,2026-10-09,UPI/FOOD/SWIGGY,,420.00,,57080.00,HYDERABAD
"""

    def simulate_database_failure(
        session,
        flush_context,
        instances
    ):
        raise SQLAlchemyError("Simulated CSV database failure")

    event.listen(
        test_db.sync_session,
        "before_flush",
        simulate_database_failure
    )

    try:
        response = await client.post(
            "/transactions/import",
            headers=auth_headers,
            files={
                "file": (
                    "failure_test.csv",
                    csv_content.encode("utf-8"),
                    "text/csv"
                )
            }
        )
    finally:
        event.remove(
            test_db.sync_session,
            "before_flush",
            simulate_database_failure
        )

    assert response.status_code == 500

    # Verify that no imported transactions remain.
    result = await test_db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == user_id
        )
    )

    assert result.scalar_one() == 0

    # Retry the import without the simulated failure.
    retry_response = await client.post(
        "/transactions/import",
        headers=auth_headers,
        files={
            "file": (
                "failure_test.csv",
                csv_content.encode("utf-8"),
                "text/csv"
            )
        }
    )

    assert retry_response.status_code == 200
    assert retry_response.json()["inserted_count"] == 3

    result = await test_db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == user_id
        )
    )

    assert result.scalar_one() == 3