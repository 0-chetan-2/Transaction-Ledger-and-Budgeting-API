
import pytest


@pytest.mark.asyncio
async def test_test_user_creation(test_user):
    assert test_user.id is not None
    assert test_user.email == "testuser@example.com"


@pytest.mark.asyncio
async def test_authenticated_user(client, auth_headers):
    response = await client.get(
        "/auth/me",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["email"] == "testuser@example.com"


@pytest.mark.asyncio
async def test_unauthenticated_request(client):
    response = await client.get("/auth/me")

    assert response.status_code == 401
