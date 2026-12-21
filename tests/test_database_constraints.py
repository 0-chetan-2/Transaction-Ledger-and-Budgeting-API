import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("amount", "transaction_type", "expected_constraint"),
    [
        ("-100.00", "expense", "ck_transactions_amount_positive"),
        ("0.00", "expense", "ck_transactions_amount_positive"),
        ("100.00", "transfer", "ck_transactions_valid_type"),
    ],
)
async def test_database_rejects_invalid_transaction_rows(
    test_db, test_user, amount, transaction_type, expected_constraint
):
    with pytest.raises(IntegrityError) as exc_info:
        async with test_db.begin_nested():
            await test_db.execute(
                text(
                    """
                    INSERT INTO transactions (
                        id,
                        user_id,
                        amount,
                        transaction_type,
                        category,
                        transaction_date,
                        source
                    )
                    VALUES (
                        gen_random_uuid(),
                        :user_id,
                        :amount,
                        :transaction_type,
                        'Food',
                        NOW(),
                        'manual'
                    )
                    """
                ),
                {
                    "user_id": test_user.id,
                    "amount": amount,
                    "transaction_type": transaction_type,
                },
            )

    assert expected_constraint in str(exc_info.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("amount", "month", "year", "expected_constraint"),
    [
        ("-50.00", 12, 2026, "ck_budgets_amount_positive"),
        ("0.00", 12, 2026, "ck_budgets_amount_positive"),
        ("500.00", 13, 2026, "ck_budgets_valid_month"),
        ("500.00", 0, 2026, "ck_budgets_valid_month"),
        ("500.00", 12, 1999, "ck_budgets_valid_year"),
        ("500.00", 12, 2101, "ck_budgets_valid_year"),
    ],
)
async def test_database_rejects_invalid_budget_rows(
    test_db, test_user, amount, month, year, expected_constraint
):
    with pytest.raises(IntegrityError) as exc_info:
        async with test_db.begin_nested():
            await test_db.execute(
                text(
                    """
                    INSERT INTO budgets (
                        id,
                        user_id,
                        category,
                        amount,
                        month,
                        year
                    )
                    VALUES (
                        gen_random_uuid(),
                        :user_id,
                        'Food',
                        :amount,
                        :month,
                        :year
                    )
                    """
                ),
                {
                    "user_id": test_user.id,
                    "amount": amount,
                    "month": month,
                    "year": year,
                },
            )

    assert expected_constraint in str(exc_info.value)
