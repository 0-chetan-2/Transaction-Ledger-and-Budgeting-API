
from datetime import datetime
from decimal import Decimal

import pytest


async def test_monthly_analytics(client, auth_headers):
    # Create income transaction
    income_response = await client.post(
        "/transactions/",
        headers=auth_headers,
        json={
            "amount": "25000.00",
            "transaction_type": "income",
            "category": "Salary",
            "description": "October salary",
            "transaction_date": "2026-10-05T10:00:00",
            "merchant": "Company"
        }
    )

    assert income_response.status_code == 201

    # Create expense transaction
    expense_response = await client.post(
        "/transactions/",
        headers=auth_headers,
        json={
            "amount": "2500.00",
            "transaction_type": "expense",
            "category": "Food",
            "description": "October groceries",
            "transaction_date": "2026-10-10T10:00:00",
            "merchant": "Supermarket"
        }
    )

    assert expense_response.status_code == 201

    # Request monthly analytics
    response = await client.get(
        "/analytics/monthly",
        params={"year": 2026},
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["year"] == 2026
    assert len(data["months"]) == 1

    october = data["months"][0]

    assert october["month"] == 10
    assert Decimal(october["income"]) == Decimal("25000.00")
    assert Decimal(october["expenses"]) == Decimal("2500.00")
    assert Decimal(october["balance"]) == Decimal("22500.00")



async def test_category_analytics(client, auth_headers):
    transactions = [
        {
            "amount": "1000.00",
            "transaction_type": "expense",
            "category": "Food",
            "transaction_date": "2026-10-05T10:00:00"
        },
        {
            "amount": "500.00",
            "transaction_type": "expense",
            "category": "Food",
            "transaction_date": "2026-10-10T10:00:00"
        },
        {
            "amount": "2000.00",
            "transaction_type": "expense",
            "category": "Shopping",
            "transaction_date": "2026-10-15T10:00:00"
        },
        {
            "amount": "25000.00",
            "transaction_type": "income",
            "category": "Salary",
            "transaction_date": "2026-10-01T10:00:00"
        }
    ]

    for transaction in transactions:
        response = await client.post(
            "/transactions/",
            headers=auth_headers,
            json=transaction
        )
        assert response.status_code == 201

    response = await client.get(
        "/analytics/categories",
        params={"month": 10, "year": 2026},
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()
    categories = data["categories"]

    assert data["month"] == 10
    assert data["year"] == 2026
    assert len(categories) == 2

    assert categories[0]["category"] == "Shopping"
    assert Decimal(categories[0]["total"]) == Decimal("2000.00")

    assert categories[1]["category"] == "Food"
    assert Decimal(categories[1]["total"]) == Decimal("1500.00")


async def test_financial_summary(client, auth_headers):
    transactions = [
        {
            "amount": "25000.00",
            "transaction_type": "income",
            "category": "Salary",
            "transaction_date": "2026-10-05T10:00:00"
        },
        {
            "amount": "5000.00",
            "transaction_type": "income",
            "category": "Freelance",
            "transaction_date": "2026-10-10T10:00:00"
        },
        {
            "amount": "3000.00",
            "transaction_type": "expense",
            "category": "Food",
            "transaction_date": "2026-10-12T10:00:00"
        },
        {
            "amount": "2000.00",
            "transaction_type": "expense",
            "category": "Shopping",
            "transaction_date": "2026-10-15T10:00:00"
        }
    ]

    for transaction in transactions:
        response = await client.post(
            "/transactions/",
            headers=auth_headers,
            json=transaction
        )
        assert response.status_code == 201

    response = await client.get(
        "/analytics/summary",
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["total_income"]) == Decimal("30000.00")
    assert Decimal(data["total_expenses"]) == Decimal("5000.00")
    assert Decimal(data["net_balance"]) == Decimal("25000.00")



async def test_analytics_for_user_without_transactions(
    client,
    auth_headers
):
    # Monthly analytics
    monthly_response = await client.get(
        "/analytics/monthly",
        params={"year": 2026},
        headers=auth_headers
    )

    assert monthly_response.status_code == 200
    assert monthly_response.json() == {
        "year": 2026,
        "months": []
    }

    # Category analytics
    category_response = await client.get(
        "/analytics/categories",
        params={"month": 10, "year": 2026},
        headers=auth_headers
    )

    assert category_response.status_code == 200
    assert category_response.json() == {
        "month": 10,
        "year": 2026,
        "categories": []
    }

    # Financial summary
    summary_response = await client.get(
        "/analytics/summary",
        headers=auth_headers
    )

    assert summary_response.status_code == 200

    summary = summary_response.json()

    assert Decimal(summary["total_income"]) == Decimal("0.00")
    assert Decimal(summary["total_expenses"]) == Decimal("0.00")
    assert Decimal(summary["net_balance"]) == Decimal("0.00")



async def test_analytics_user_isolation(
    client,
    auth_headers,
    test_user,
    test_db
):
    from app.models.user import User
    from app.core.security import hash_password
    from app.core.security import create_access_token

    # Create a second user
    another_user = User(
        username="analytics_test_user",
        email="analytics_test@example.com",
        password_hash=hash_password("TestPassword123")
    )

    test_db.add(another_user)
    await test_db.commit()
    await test_db.refresh(another_user)

    # Add a transaction belonging to the second user
    response = await client.post(
        "/transactions/",
        headers={
            "Authorization": f"Bearer {create_access_token({'sub': str(another_user.id)})}"
        },
        json={
            "amount": "50000.00",
            "transaction_type": "income",
            "category": "Salary",
            "transaction_date": "2026-10-05T10:00:00"
        }
    )

    assert response.status_code == 201

    # First user should not see the second user's income
    summary_response = await client.get(
        "/analytics/summary",
        headers=auth_headers
    )

    assert summary_response.status_code == 200

    summary = summary_response.json()

    assert Decimal(summary["total_income"]) == Decimal("0.00")
    assert Decimal(summary["total_expenses"]) == Decimal("0.00")
    assert Decimal(summary["net_balance"]) == Decimal("0.00")


@pytest.mark.asyncio
async def test_analytics_uses_ist_calendar_year_for_utc_and_ist_instants(
    client, auth_headers
):
    transactions = [
        ("2025-12-31T23:59:59+05:30", "expense", "1.00"),
        ("2025-12-31T23:59:59.999999+05:30", "expense", "2.00"),
        ("2026-01-01T00:00:00+05:30", "income", "3.00"),
        # Same instant as the preceding transaction, expressed in UTC.
        ("2025-12-31T18:30:00+00:00", "income", "3.00"),
        ("2026-01-01T00:00:00.000001+05:30", "expense", "4.00"),
    ]
    created = []
    for transaction_date, transaction_type, amount in transactions:
        response = await client.post(
            "/transactions/",
            headers=auth_headers,
            json={
                "amount": amount,
                "transaction_type": transaction_type,
                "category": "Boundary",
                "transaction_date": transaction_date,
            },
        )
        assert response.status_code == 201
        created.append(response.json())

    assert datetime.fromisoformat(created[2]["transaction_date"]) == datetime.fromisoformat(
        created[3]["transaction_date"]
    )

    previous_year = await client.get(
        "/analytics/monthly",
        params={"year": 2025},
        headers=auth_headers,
    )
    next_year = await client.get(
        "/analytics/monthly",
        params={"year": 2026},
        headers=auth_headers,
    )
    december_categories = await client.get(
        "/analytics/categories",
        params={"month": 12, "year": 2025},
        headers=auth_headers,
    )
    january_categories = await client.get(
        "/analytics/categories",
        params={"month": 1, "year": 2026},
        headers=auth_headers,
    )

    assert previous_year.status_code == next_year.status_code == 200
    assert previous_year.json()["months"] == [
        {
            "month": 12,
            "income": "0.00",
            "expenses": "3.00",
            "balance": "-3.00",
        }
    ]
    assert next_year.json()["months"] == [
        {
            "month": 1,
            "income": "6.00",
            "expenses": "4.00",
            "balance": "2.00",
        }
    ]
    assert december_categories.json()["categories"] == [
        {"category": "Boundary", "total": "3.00"}
    ]
    assert january_categories.json()["categories"] == [
        {"category": "Boundary", "total": "4.00"}
    ]
