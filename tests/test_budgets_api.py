import pytest
import uuid

from sqlalchemy import select, func

from app.models.budget import Budget
from app.models.user import User
from app.core.security import create_access_token


@pytest.mark.asyncio
async def test_create_budget(client, auth_headers):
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


@pytest.mark.asyncio
async def test_duplicate_budget(client, auth_headers):
    payload = {"category": "Food", "amount": "5000.00", "month": 11, "year": 2026}

    first = await client.post("/budgets/", headers=auth_headers, json=payload)

    second = await client.post("/budgets/", headers=auth_headers, json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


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
async def test_update_budget_rejects_duplicate_period(client, auth_headers):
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