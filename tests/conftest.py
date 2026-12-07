
import os

import pytest
import pytest_asyncio

from dotenv import load_dotenv
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine,
)
from sqlalchemy import select
from tests.database_safety import validate_test_database_url

load_dotenv()

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
# Validate all target fields before importing the application engine or exposing
# any fixture that creates/drops tables. Errors contain field names only.
validate_test_database_url(TEST_DATABASE_URL)

from app.db import session as app_db_session


_original_async_engine_connect = AsyncEngine.connect


def guarded_async_engine_connect(self, *args, **kwargs):
    if self is app_db_session.engine:
        raise RuntimeError(
            "The application-wide database engine is disabled in tests; "
            "use the isolated TEST_DATABASE_URL engine instead"
        )

    return _original_async_engine_connect(self, *args, **kwargs)


# Install this before importing the app and its API routes. Connections from
# the explicit test_engine fixture continue through SQLAlchemy's original method.
AsyncEngine.connect = guarded_async_engine_connect

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.models.user import User
from app.core.security import create_access_token


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL, # type: ignore
        echo=False,
        pool_pre_ping=True
    )

    # Create tables in the isolated test database.
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    # Remove test tables after the test.
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def test_db(test_engine):
    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=True
    )

    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(test_db):

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_db, None)


@pytest_asyncio.fixture
async def test_user(test_db):
    user = User(
        username="testuser",
        email="testuser@example.com",
        password_hash="test-password-hash"
    )

    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)

    return user


@pytest.fixture
def auth_headers(test_user):
    token = create_access_token(
        {"sub": str(test_user.id)}
    )

    return {
        "Authorization": f"Bearer {token}"
    }

@pytest_asyncio.fixture
async def concurrent_client(test_engine):

    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=True
    )

    async def override_get_db():
        async with TestSessionLocal() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(
            transport=transport,
            base_url="http://test"
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)

