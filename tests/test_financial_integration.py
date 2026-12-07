from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.budget import Budget
from app.models.user import User


async def create_transaction(
    client,
    headers,
    *,
    amount,
    transaction_type,
    category,
    transaction_date,
):
    return await client.post(
        "/transactions/",
        headers=headers,
        json={
            "amount": amount,
            "transaction_type": transaction_type,
            "category": category,
            "transaction_date": transaction_date,
        },
    )


async def get_summary(client, headers):
    response = await client.get("/analytics/summary", headers=headers)
    assert response.status_code == 200
    return response.json()


async def get_budget_spending_rows(client, headers):
    return await client.get(
        "/transactions/",
        params={
            "category": "Food",
            "transaction_type": "expense",
            "start_date": "2026-01-01T00:00:00+05:30",
            "end_date": "2026-01-31T23:59:59.999999+05:30",
            "limit": 100,
        },
        headers=headers,
    )


@pytest.mark.asyncio
async def test_transaction_update_and_delete_propagate_to_ist_analytics(
    client, auth_headers
):
    december_income = await create_transaction(
        client,
        auth_headers,
        amount="100.10",
        transaction_type="income",
        category="Salary",
        transaction_date="2025-12-31T23:59:59.999999+05:30",
    )
    january_expense = await create_transaction(
        client,
        auth_headers,
        amount="0.10",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-01-01T00:00:00+05:30",
    )
    february_expense = await create_transaction(
        client,
        auth_headers,
        amount="0.20",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-02-01T12:00:00+05:30",
    )
    assert [
        december_income.status_code,
        january_expense.status_code,
        february_expense.status_code,
    ] == [201, 201, 201]

    initial_summary = await get_summary(client, auth_headers)
    assert Decimal(initial_summary["total_income"]) == Decimal("100.10")
    assert Decimal(initial_summary["total_expenses"]) == Decimal("0.30")
    assert Decimal(initial_summary["net_balance"]) == Decimal("99.80")

    year_2025 = await client.get(
        "/analytics/monthly", params={"year": 2025}, headers=auth_headers
    )
    year_2026 = await client.get(
        "/analytics/monthly", params={"year": 2026}, headers=auth_headers
    )
    january_categories = await client.get(
        "/analytics/categories",
        params={"month": 1, "year": 2026},
        headers=auth_headers,
    )
    assert year_2025.json()["months"] == [
        {
            "month": 12,
            "income": "100.10",
            "expenses": "0.00",
            "balance": "100.10",
        }
    ]
    assert [
        (item["month"], Decimal(item["expenses"]))
        for item in year_2026.json()["months"]
    ] == [(1, Decimal("0.10")), (2, Decimal("0.20"))]
    assert january_categories.json()["categories"] == [
        {"category": "Food", "total": "0.10"}
    ]

    update_response = await client.put(
        f"/transactions/{january_expense.json()['id']}",
        headers=auth_headers,
        json={"amount": "0.30", "category": "Travel"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["amount"] == "0.30"

    updated_summary = await get_summary(client, auth_headers)
    assert Decimal(updated_summary["total_income"]) == Decimal("100.10")
    assert Decimal(updated_summary["total_expenses"]) == Decimal("0.50")
    assert Decimal(updated_summary["net_balance"]) == Decimal("99.60")
    updated_months = await client.get(
        "/analytics/monthly", params={"year": 2026}, headers=auth_headers
    )
    assert [
        (item["month"], Decimal(item["expenses"]))
        for item in updated_months.json()["months"]
    ] == [(1, Decimal("0.30")), (2, Decimal("0.20"))]
    updated_categories = await client.get(
        "/analytics/categories",
        params={"month": 1, "year": 2026},
        headers=auth_headers,
    )
    assert updated_categories.json()["categories"] == [
        {"category": "Travel", "total": "0.30"}
    ]

    delete_response = await client.delete(
        f"/transactions/{february_expense.json()['id']}",
        headers=auth_headers,
    )
    assert delete_response.status_code == 204

    final_summary = await get_summary(client, auth_headers)
    assert Decimal(final_summary["total_income"]) == Decimal("100.10")
    assert Decimal(final_summary["total_expenses"]) == Decimal("0.30")
    assert Decimal(final_summary["net_balance"]) == Decimal("99.80")
    final_months = await client.get(
        "/analytics/monthly", params={"year": 2026}, headers=auth_headers
    )
    assert final_months.json()["months"] == [
        {
            "month": 1,
            "income": "0.00",
            "expenses": "0.30",
            "balance": "-0.30",
        }
    ]
    final_categories = await client.get(
        "/analytics/categories",
        params={"month": 2, "year": 2026},
        headers=auth_headers,
    )
    assert final_categories.json()["categories"] == []


@pytest.mark.asyncio
async def test_csv_import_reimport_propagates_once_to_reports_and_budget_filter(
    client, auth_headers, test_db
):
    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2025-12-31,2025-12-31,Year-end debit,INTEGRATION-DEC,12.34,,100.00,HYDERABAD
2026-01-01,2026-01-01,New-year credit,INTEGRATION-JAN,,50.20,150.20,HYDERABAD
"""
    file_payload = {
        "file": ("year-boundary.csv", csv_content.encode("utf-8"), "text/csv")
    }
    first_import = await client.post(
        "/transactions/import", headers=auth_headers, files=file_payload
    )
    assert first_import.status_code == 200
    assert first_import.json()["inserted_count"] == 2

    budget_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Uncategorized",
            "amount": "100.00",
            "month": 12,
            "year": 2025,
        },
    )
    assert budget_response.status_code == 201

    retrieved = await client.get(
        "/transactions/",
        params={"limit": 100},
        headers=auth_headers,
    )
    assert retrieved.status_code == 200
    assert retrieved.json()["total"] == 2
    assert {item["source"] for item in retrieved.json()["transactions"]} == {"csv"}

    # The budget page asks for this expense/category/month slice to calculate
    # actual spending; the budget API itself only returns the allocation.
    december_spending_rows = await client.get(
        "/transactions/",
        params={
            "category": "Uncategorized",
            "transaction_type": "expense",
            "start_date": "2025-12-01T00:00:00+05:30",
            "end_date": "2025-12-31T23:59:59.999999+05:30",
            "limit": 100,
        },
        headers=auth_headers,
    )
    assert december_spending_rows.status_code == 200
    spending_amounts = [
        Decimal(item["amount"])
        for item in december_spending_rows.json()["transactions"]
    ]
    assert spending_amounts == [Decimal("12.34")]

    december = await client.get(
        "/analytics/monthly", params={"year": 2025}, headers=auth_headers
    )
    january = await client.get(
        "/analytics/monthly", params={"year": 2026}, headers=auth_headers
    )
    december_categories = await client.get(
        "/analytics/categories",
        params={"month": 12, "year": 2025},
        headers=auth_headers,
    )
    summary = await get_summary(client, auth_headers)
    assert december.json()["months"] == [
        {
            "month": 12,
            "income": "0.00",
            "expenses": "12.34",
            "balance": "-12.34",
        }
    ]
    assert january.json()["months"] == [
        {
            "month": 1,
            "income": "50.20",
            "expenses": "0.00",
            "balance": "50.20",
        }
    ]
    assert december_categories.json()["categories"] == [
        {"category": "Uncategorized", "total": "12.34"}
    ]
    assert Decimal(summary["total_income"]) == Decimal("50.20")
    assert Decimal(summary["total_expenses"]) == Decimal("12.34")
    assert Decimal(summary["net_balance"]) == Decimal("37.86")

    second_import = await client.post(
        "/transactions/import", headers=auth_headers, files=file_payload
    )
    assert second_import.status_code == 200
    assert second_import.json()["inserted_count"] == 0
    assert second_import.json()["duplicate_count"] == 2

    final_summary = await get_summary(client, auth_headers)
    assert final_summary == summary
    final_list = await client.get(
        "/transactions/", params={"limit": 100}, headers=auth_headers
    )
    assert final_list.json()["total"] == 2
    assert [
        Decimal(item["amount"]) for item in final_list.json()["transactions"]
    ] == [Decimal("50.20"), Decimal("12.34")]

    final_december = await client.get(
        "/analytics/monthly", params={"year": 2025}, headers=auth_headers
    )
    final_january = await client.get(
        "/analytics/monthly", params={"year": 2026}, headers=auth_headers
    )
    final_categories = await client.get(
        "/analytics/categories",
        params={"month": 12, "year": 2025},
        headers=auth_headers,
    )
    final_spending_rows = await client.get(
        "/transactions/",
        params={
            "category": "Uncategorized",
            "transaction_type": "expense",
            "start_date": "2025-12-01T00:00:00+05:30",
            "end_date": "2025-12-31T23:59:59.999999+05:30",
            "limit": 100,
        },
        headers=auth_headers,
    )
    assert final_december.json()["months"] == december.json()["months"]
    assert final_january.json()["months"] == january.json()["months"]
    assert final_categories.json()["categories"] == december_categories.json()["categories"]
    assert [
        Decimal(item["amount"])
        for item in final_spending_rows.json()["transactions"]
    ] == [Decimal("12.34")]

    stored = await test_db.execute(
        select(Budget).where(
            Budget.category == "Uncategorized",
            Budget.month == 12,
            Budget.year == 2025,
        )
    )
    assert stored.scalar_one().amount == Decimal("100.00")


@pytest.mark.asyncio
async def test_transaction_updates_and_deletes_change_ist_budget_spending_slice(
    client, auth_headers
):
    budget = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "10.00", "month": 1, "year": 2026},
    )
    assert budget.status_code == 201

    start_expense = await create_transaction(
        client,
        auth_headers,
        amount="0.10",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-01-01T00:00:00+05:30",
    )
    end_expense = await create_transaction(
        client,
        auth_headers,
        amount="0.20",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-01-31T23:59:59.999999+05:30",
    )
    income = await create_transaction(
        client,
        auth_headers,
        amount="100.00",
        transaction_type="income",
        category="Food",
        transaction_date="2026-01-15T12:00:00+05:30",
    )
    other_category = await create_transaction(
        client,
        auth_headers,
        amount="5.00",
        transaction_type="expense",
        category="Travel",
        transaction_date="2026-01-15T12:00:00+05:30",
    )
    next_month = await create_transaction(
        client,
        auth_headers,
        amount="7.00",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-02-01T00:00:00+05:30",
    )
    assert all(
        response.status_code == 201
        for response in (start_expense, end_expense, income, other_category, next_month)
    )

    initial_rows = await get_budget_spending_rows(client, auth_headers)
    assert initial_rows.status_code == 200
    assert sum(
        (Decimal(row["amount"]) for row in initial_rows.json()["transactions"]),
        Decimal("0.00"),
    ) == Decimal("0.30")
    assert {row["id"] for row in initial_rows.json()["transactions"]} == {
        start_expense.json()["id"],
        end_expense.json()["id"],
    }

    update_response = await client.put(
        f"/transactions/{start_expense.json()['id']}",
        headers=auth_headers,
        json={"amount": "0.50", "category": "Travel"},
    )
    assert update_response.status_code == 200
    after_update = await get_budget_spending_rows(client, auth_headers)
    assert [
        Decimal(row["amount"]) for row in after_update.json()["transactions"]
    ] == [Decimal("0.20")]

    delete_response = await client.delete(
        f"/transactions/{end_expense.json()['id']}",
        headers=auth_headers,
    )
    assert delete_response.status_code == 204
    after_delete = await get_budget_spending_rows(client, auth_headers)
    assert after_delete.json()["transactions"] == []


@pytest.mark.asyncio
async def test_same_category_period_remains_isolated_across_users_and_reports(
    client, auth_headers, test_db, test_user
):
    other_user = User(
        username="integration_other_user",
        email="integration-other@example.com",
        password_hash="test-hash",
    )
    test_db.add(other_user)
    await test_db.commit()
    await test_db.refresh(other_user)
    other_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(other_user.id)})}"
    }

    owner_transaction = await create_transaction(
        client,
        auth_headers,
        amount="100.05",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-01-10T12:00:00+05:30",
    )
    other_transaction = await create_transaction(
        client,
        other_headers,
        amount="200.15",
        transaction_type="expense",
        category="Food",
        transaction_date="2026-01-10T12:00:00+05:30",
    )
    assert owner_transaction.status_code == other_transaction.status_code == 201

    for headers, amount in ((auth_headers, "500.00"), (other_headers, "750.00")):
        response = await client.post(
            "/budgets/",
            headers=headers,
            json={"category": "Food", "amount": amount, "month": 1, "year": 2026},
        )
        assert response.status_code == 201

    csv_content = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-01-11,2026-01-11,Shared fingerprint,SHARED-IMPORT,1.25,,300.00,HYDERABAD
"""
    file_payload = {
        "file": ("shared.csv", csv_content.encode("utf-8"), "text/csv")
    }
    owner_import = await client.post(
        "/transactions/import", headers=auth_headers, files=file_payload
    )
    other_import = await client.post(
        "/transactions/import", headers=other_headers, files=file_payload
    )
    owner_reimport = await client.post(
        "/transactions/import", headers=auth_headers, files=file_payload
    )
    assert owner_import.json()["inserted_count"] == 1
    assert other_import.json()["inserted_count"] == 1
    assert owner_reimport.json()["inserted_count"] == 0
    assert owner_reimport.json()["duplicate_count"] == 1

    for headers, user_id, expected_expenses, expected_food, expected_budget in (
        (auth_headers, test_user.id, "101.30", "100.05", "500.00"),
        (other_headers, other_user.id, "201.40", "200.15", "750.00"),
    ):
        transactions = await client.get(
            "/transactions/", params={"limit": 100}, headers=headers
        )
        assert transactions.status_code == 200
        assert transactions.json()["total"] == 2
        assert {row["user_id"] for row in transactions.json()["transactions"]} == {
            str(user_id)
        }

        summary = await get_summary(client, headers)
        assert Decimal(summary["total_income"]) == Decimal("0.00")
        assert Decimal(summary["total_expenses"]) == Decimal(expected_expenses)
        assert Decimal(summary["net_balance"]) == -Decimal(expected_expenses)

        monthly = await client.get(
            "/analytics/monthly",
            params={"year": 2026},
            headers=headers,
        )
        assert monthly.json()["months"] == [
            {
                "month": 1,
                "income": "0.00",
                "expenses": expected_expenses,
                "balance": str(-Decimal(expected_expenses)),
            }
        ]

        categories = await client.get(
            "/analytics/categories",
            params={"month": 1, "year": 2026},
            headers=headers,
        )
        category_totals = {
            item["category"]: Decimal(item["total"])
            for item in categories.json()["categories"]
        }
        assert category_totals == {
            "Food": Decimal(expected_food),
            "Uncategorized": Decimal("1.25"),
        }

        budgets = await client.get(
            "/budgets/",
            params={"month": 1, "year": 2026},
            headers=headers,
        )
        assert budgets.status_code == 200
        assert len(budgets.json()) == 1
        assert budgets.json()[0]["category"] == "Food"
        assert budgets.json()[0]["amount"] == expected_budget
        assert budgets.json()[0]["user_id"] == str(user_id)
