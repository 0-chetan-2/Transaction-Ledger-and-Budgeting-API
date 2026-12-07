
import pytest

from sqlalchemy.exc import SQLAlchemyError


@pytest.mark.asyncio
async def test_health_check_uses_injected_database_session(
    client, test_db, monkeypatch
):
    executed_statements = []

    async def execute_on_injected_session(statement, *args, **kwargs):
        executed_statements.append(statement)

    monkeypatch.setattr(test_db, "execute", execute_on_injected_session)

    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected"
    }
    assert [str(statement) for statement in executed_statements] == ["SELECT 1"]


@pytest.mark.asyncio
async def test_health_check_database_failure(client, test_db, monkeypatch):
    async def fail_execute(statement, *args, **kwargs):
        raise SQLAlchemyError("Database unavailable")

    monkeypatch.setattr(test_db, "execute", fail_execute)

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "unhealthy",
        "database": "disconnected"
    }
