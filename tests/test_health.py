
import pytest

from sqlalchemy.exc import SQLAlchemyError
import app.main as main_module


class FailingConnection:
    async def __aenter__(self):
        raise SQLAlchemyError("Database unavailable")

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FailingEngine:
    def connect(self):
        return FailingConnection()

    async def dispose(self):
        pass


@pytest.mark.asyncio
async def test_health_check_success(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected"
    }


@pytest.mark.asyncio
async def test_health_check_database_failure(client, monkeypatch):
    monkeypatch.setattr(
        main_module,
        "engine",
        FailingEngine()
    )

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "unhealthy",
        "database": "disconnected"
    }
