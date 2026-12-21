import asyncio
import pytest
import uuid
from decimal import Decimal
from httpx import AsyncClient, ASGITransport

from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError

from app.models.budget import Budget
from app.models.user import User
from app.core.security import create_access_token
from app.main import app


@pytest.mark.asyncio
async def test_create_budget(client, auth_headers, test_db, test_user):
    response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    assert response.status_code == 201

    data = response.json()

    assert data["category"] == "Food"
    assert data["amount"] == "5000.00"
    assert data["month"] == 11
    assert data["year"] == 2026
    assert "id" in data
    assert "user_id" in data
    assert data["user_id"] == str(test_user.id)

    result = await test_db.execute(
        select(Budget).where(Budget.id == uuid.UUID(data["id"]))
    )
    budget = result.scalar_one()
    assert isinstance(budget.amount, Decimal)
    assert budget.amount == Decimal("5000.00")
    assert budget.category == "Food"
    assert budget.month == 11
    assert budget.year == 2026


@pytest.mark.asyncio
async def test_duplicate_budget(client, auth_headers, test_db, test_user):
    payload = {"category": "Food", "amount": "5000.00", "month": 11, "year": 2026}
    user_id = test_user.id

    first = await client.post("/budgets/", headers=auth_headers, json=payload)

    second = await client.post("/budgets/", headers=auth_headers, json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {
        "detail": "A budget already exists for this category and period"
    }

    result = await test_db.execute(
        select(func.count(Budget.id)).where(
            Budget.user_id == user_id,
            Budget.category == "Food",
            Budget.month == 11,
            Budget.year == 2026,
        )
    )
    assert result.scalar_one() == 1


@pytest.mark.asyncio
async def test_list_budgets(client, auth_headers):
    await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    response = await client.get("/budgets/", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_filter_budgets(client, auth_headers):
    await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    response = await client.get("/budgets/?month=11&year=2026", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1

    response = await client.get("/budgets/?month=12&year=2026", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 0


@pytest.mark.asyncio
async def test_get_budget(client, auth_headers):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Travel", "amount": "3000.00", "month": 11, "year": 2026},
    )

    budget_id = create_response.json()["id"]

    response = await client.get(f"/budgets/{budget_id}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["category"] == "Travel"


@pytest.mark.asyncio
async def test_get_budget_rejects_nonexistent_id(client, auth_headers):
    response = await client.get(
        f"/budgets/{uuid.uuid4()}",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Budget not found"}


@pytest.mark.asyncio
async def test_same_period_budget_is_allowed_for_different_users_and_filters_are_scoped(
    client, auth_headers, test_db, test_user
):
    owner_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )
    other_user = User(
        username="budget_scope_user",
        email="budget-scope@example.com",
        password_hash="test-hash",
    )
    test_db.add(other_user)
    await test_db.commit()
    await test_db.refresh(other_user)
    other_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(other_user.id)})}"
    }
    other_response = await client.post(
        "/budgets/",
        headers=other_headers,
        json={"category": "Food", "amount": "7500.25", "month": 11, "year": 2026},
    )

    assert owner_response.status_code == 201
    assert other_response.status_code == 201

    owner_list = await client.get(
        "/budgets/?month=11&year=2026",
        headers=auth_headers,
    )
    other_list = await client.get(
        "/budgets/?month=11&year=2026",
        headers=other_headers,
    )

    assert owner_list.status_code == 200
    assert other_list.status_code == 200
    assert len(owner_list.json()) == len(other_list.json()) == 1
    assert owner_list.json()[0]["user_id"] == str(test_user.id)
    assert owner_list.json()[0]["amount"] == "5000.00"
    assert other_list.json()[0]["user_id"] == str(other_user.id)
    assert other_list.json()[0]["amount"] == "7500.25"


@pytest.mark.asyncio
async def test_update_budget(client, auth_headers):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    budget_id = create_response.json()["id"]

    response = await client.put(
        f"/budgets/{budget_id}", headers=auth_headers, json={"amount": "6500.00"}
    )

    assert response.status_code == 200
    assert response.json()["amount"] == "6500.00"


@pytest.mark.asyncio
async def test_delete_budget(client, auth_headers):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Shopping", "amount": "2500.00", "month": 11, "year": 2026},
    )

    budget_id = create_response.json()["id"]

    response = await client.delete(f"/budgets/{budget_id}", headers=auth_headers)

    assert response.status_code == 204

    get_response = await client.get(f"/budgets/{budget_id}", headers=auth_headers)

    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_create_budget_rejects_zero_amount(client, auth_headers):
    response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "0.00", "month": 11, "year": 2026},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_budget_rejects_negative_amount(client, auth_headers):
    response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "-500.00", "month": 11, "year": 2026},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_budget_rejects_invalid_month(client, auth_headers):
    response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 13, "year": 2026},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_fields",
    [
        pytest.param({"amount": "1.001"}, id="amount-precision"),
        pytest.param({"amount": "10000000000.00"}, id="amount-over-maximum"),
        pytest.param({"month": 0}, id="month-too-low"),
        pytest.param({"year": 1999}, id="year-too-low"),
        pytest.param({"year": 2101}, id="year-too-high"),
        pytest.param({"category": ""}, id="empty-category"),
        pytest.param({"category": "x" * 101}, id="category-too-long"),
    ],
)
async def test_create_budget_rejects_invalid_field_values(
    client, auth_headers, invalid_fields
):
    payload = {
        "category": "Food",
        "amount": "2500.00",
        "month": 6,
        "year": 2026,
    }
    payload.update(invalid_fields)

    response = await client.post("/budgets/", headers=auth_headers, json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "missing_field",
    ["category", "amount", "month", "year"],
)
async def test_create_budget_requires_all_fields(client, auth_headers, missing_field):
    payload = {
        "category": "Food",
        "amount": "2500.00",
        "month": 6,
        "year": 2026,
    }
    payload.pop(missing_field)

    response = await client.post("/budgets/", headers=auth_headers, json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_budget_preserves_decimal_at_supported_maximum(
    client, auth_headers, test_db, test_user
):
    response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Maximum",
            "amount": "9999999999.99",
            "month": 12,
            "year": 2100,
        },
    )

    assert response.status_code == 201
    assert response.json()["amount"] == "9999999999.99"
    assert response.json()["month"] == 12
    assert response.json()["year"] == 2100

    result = await test_db.execute(
        select(Budget).where(
            Budget.user_id == test_user.id,
            Budget.category == "Maximum",
        )
    )
    budget = result.scalar_one()
    assert isinstance(budget.amount, Decimal)
    assert budget.amount == Decimal("9999999999.99")


@pytest.mark.asyncio
async def test_update_budget_rejects_empty_body(client, auth_headers):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    budget_id = create_response.json()["id"]

    response = await client.put(f"/budgets/{budget_id}", headers=auth_headers, json={})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_budget_rejects_null_amount(client, auth_headers):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    budget_id = create_response.json()["id"]

    response = await client.put(
        f"/budgets/{budget_id}", headers=auth_headers, json={"amount": None}
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_budget_rejects_duplicate_period(
    client, auth_headers, test_user
):
    first = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    second = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Travel", "amount": "3000.00", "month": 11, "year": 2026},
    )

    assert first.status_code == 201
    assert second.status_code == 201

    second_id = second.json()["id"]

    response = await client.put(
        f"/budgets/{second_id}", headers=auth_headers, json={"category": "Food"}
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "A budget already exists for this category and period"
    }

    budgets = await client.get("/budgets/", headers=auth_headers)
    assert budgets.status_code == 200
    by_category = {budget["category"]: budget for budget in budgets.json()}
    assert by_category["Food"]["amount"] == "5000.00"
    assert by_category["Travel"]["amount"] == "3000.00"
    assert all(budget["user_id"] == str(test_user.id) for budget in budgets.json())


@pytest.mark.asyncio
async def test_update_budget_category_only_preserves_decimal_amount(
    client, auth_headers
):
    created = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "1234.56", "month": 8, "year": 2026},
    )
    budget_id = created.json()["id"]

    response = await client.put(
        f"/budgets/{budget_id}",
        headers=auth_headers,
        json={"category": "Travel"},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Travel"
    assert response.json()["amount"] == "1234.56"
    assert response.json()["month"] == 8
    assert response.json()["year"] == 2026


@pytest.mark.asyncio
async def test_update_budget_multiple_fields_persists_exact_values(
    client, auth_headers, test_db, test_user
):
    created = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "1000.00", "month": 5, "year": 2026},
    )
    budget_id = uuid.UUID(created.json()["id"])

    response = await client.put(
        f"/budgets/{budget_id}",
        headers=auth_headers,
        json={"category": "Travel", "amount": "9876.54", "month": 12, "year": 2100},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Travel"
    assert response.json()["amount"] == "9876.54"
    assert response.json()["month"] == 12
    assert response.json()["year"] == 2100

    result = await test_db.execute(
        select(Budget).where(Budget.id == budget_id, Budget.user_id == test_user.id)
    )
    budget = result.scalar_one()
    assert isinstance(budget.amount, Decimal)
    assert budget.amount == Decimal("9876.54")
    assert (budget.category, budget.month, budget.year) == ("Travel", 12, 2100)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_fields",
    [
        pytest.param({"amount": "0.00"}, id="zero-amount"),
        pytest.param({"amount": "-1.00"}, id="negative-amount"),
        pytest.param({"amount": "1.001"}, id="amount-precision"),
        pytest.param({"month": 0}, id="month-too-low"),
        pytest.param({"month": 13}, id="month-too-high"),
        pytest.param({"year": 1999}, id="year-too-low"),
        pytest.param({"year": 2101}, id="year-too-high"),
        pytest.param({"category": ""}, id="empty-category"),
        pytest.param({"category": None}, id="null-category"),
    ],
)
async def test_update_budget_rejects_invalid_field_values(
    client, auth_headers, invalid_fields
):
    created = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )

    response = await client.put(
        f"/budgets/{created.json()['id']}",
        headers=auth_headers,
        json=invalid_fields,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_budget_rejects_nonexistent_id(client, auth_headers):
    response = await client.put(
        f"/budgets/{uuid.uuid4()}",
        headers=auth_headers,
        json={"amount": "100.00"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Budget not found"}
@pytest.mark.asyncio
async def test_user_cannot_access_another_users_budget(
    client, auth_headers, test_db
):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 11,
            "year": 2026
        }
    )

    budget_id = create_response.json()["id"]

    second_user = User(
        username="seconduser",
        email="seconduser@example.com",
        password_hash="test-hash"
    )

    test_db.add(second_user)
    await test_db.commit()
    await test_db.refresh(second_user)

    token = create_access_token({"sub": str(second_user.id)})
    second_user_headers = {
        "Authorization": f"Bearer {token}"
    }

    response = await client.get(
        f"/budgets/{budget_id}",
        headers=second_user_headers
    )

    assert response.status_code == 404
    
@pytest.mark.asyncio
async def test_unauthenticated_user_cannot_create_budget(client):
    response = await client.post(
        "/budgets/",
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 11,
            "year": 2026
        }
    )

    assert response.status_code == 401
    
@pytest.mark.asyncio
async def test_budget_list_is_user_specific(
    client, auth_headers, test_db
):
    await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 11,
            "year": 2026
        }
    )

    second_user = User(
        username="seconduser",
        email="seconduser@example.com",
        password_hash="test-hash"
    )

    test_db.add(second_user)
    await test_db.commit()
    await test_db.refresh(second_user)

    token = create_access_token({"sub": str(second_user.id)})
    second_user_headers = {
        "Authorization": f"Bearer {token}"
    }

    response = await client.get(
        "/budgets/",
        headers=second_user_headers
    )

    assert response.status_code == 200
    assert response.json() == []
    
@pytest.mark.asyncio
async def test_user_cannot_update_another_users_budget(
    client, auth_headers, test_db
):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 11,
            "year": 2026
        }
    )

    budget_id = create_response.json()["id"]

    second_user = User(
        username="seconduser",
        email="seconduser@example.com",
        password_hash="test-hash"
    )
    test_db.add(second_user)
    await test_db.commit()
    await test_db.refresh(second_user)

    token = create_access_token({"sub": str(second_user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.put(
        f"/budgets/{budget_id}",
        headers=headers,
        json={"amount": "9000.00"}
    )

    assert response.status_code == 404
    owner_get = await client.get(
        f"/budgets/{budget_id}",
        headers=auth_headers,
    )
    assert owner_get.status_code == 200
    assert owner_get.json()["amount"] == "5000.00"
    
@pytest.mark.asyncio
async def test_user_cannot_delete_another_users_budget(
    client, auth_headers, test_db
):
    create_response = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={
            "category": "Travel",
            "amount": "3000.00",
            "month": 11,
            "year": 2026
        }
    )

    budget_id = create_response.json()["id"]

    second_user = User(
        username="seconduser",
        email="seconduser@example.com",
        password_hash="test-hash"
    )
    test_db.add(second_user)
    await test_db.commit()
    await test_db.refresh(second_user)

    token = create_access_token({"sub": str(second_user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.delete(
        f"/budgets/{budget_id}",
        headers=headers
    )

    assert response.status_code == 404
    owner_get = await client.get(
        f"/budgets/{budget_id}",
        headers=auth_headers,
    )
    assert owner_get.status_code == 200


@pytest.mark.asyncio
async def test_delete_budget_rejects_nonexistent_id(client, auth_headers):
    response = await client.delete(
        f"/budgets/{uuid.uuid4()}",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Budget not found"}


@pytest.mark.asyncio
async def test_budget_delete_database_failure_rolls_back_and_returns_server_error(
    client, auth_headers, test_db, monkeypatch
):
    created = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "Food", "amount": "5000.00", "month": 11, "year": 2026},
    )
    assert created.status_code == 201
    budget_id = uuid.UUID(created.json()["id"])

    async def fail_commit():
        raise SQLAlchemyError("Simulated budget deletion failure")

    monkeypatch.setattr(test_db, "commit", fail_commit)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as failure_client:
        response = await failure_client.delete(
            f"/budgets/{budget_id}",
            headers=auth_headers,
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Failed to delete budget"}
    assert not any(budget.id == budget_id for budget in test_db.deleted)

    # The route's rollback should leave this same session ready for further work.
    assert (await test_db.execute(select(1))).scalar_one() == 1
    result = await test_db.execute(
        select(Budget).where(Budget.id == budget_id)
    )
    assert result.scalar_one_or_none() is not None


@pytest.mark.asyncio
async def test_sequential_delete_budget_returns_204_then_404(
    client, auth_headers
):
    created = await client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "SeqDelete", "amount": "1500.00", "month": 11, "year": 2026},
    )
    assert created.status_code == 201
    budget_id = created.json()["id"]

    first = await client.delete(f"/budgets/{budget_id}", headers=auth_headers)
    second = await client.delete(f"/budgets/{budget_id}", headers=auth_headers)

    assert first.status_code == 204
    assert second.status_code == 404
    assert second.json() == {"detail": "Budget not found"}


@pytest.mark.asyncio
async def test_concurrent_delete_budget_returns_single_204_and_404(
    concurrent_client, auth_headers
):
    created = await concurrent_client.post(
        "/budgets/",
        headers=auth_headers,
        json={"category": "RaceDelete", "amount": "1500.00", "month": 11, "year": 2026},
    )
    assert created.status_code == 201
    budget_id = created.json()["id"]

    responses = await asyncio.gather(
        concurrent_client.delete(f"/budgets/{budget_id}", headers=auth_headers),
        concurrent_client.delete(f"/budgets/{budget_id}", headers=auth_headers),
    )

    assert sorted(response.status_code for response in responses) == [204, 404]
    get_response = await concurrent_client.get(
        f"/budgets/{budget_id}", headers=auth_headers
    )
    assert get_response.status_code == 404
