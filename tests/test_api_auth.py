
import asyncio
import pytest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from jose import jwt
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.security import verify_password
from app.db.session import get_db
from app.main import app
from app.models.user import User


def registration_payload(**overrides):
    payload = {
        "username": "auth_test_user",
        "email": "auth-test@example.com",
        "password": "CorrectHorseBattery9",
    }
    payload.update(overrides)
    return payload


def signed_token(claims):
    return jwt.encode(
        claims,
        settings.secret_key,
        algorithm=settings.algorithm,
    )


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


@pytest.mark.asyncio
async def test_register_creates_user_with_hashed_password(client, test_db):
    payload = registration_payload()

    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 201
    response_data = response.json()
    assert response_data["username"] == payload["username"]
    assert response_data["email"] == payload["email"]
    assert response_data["id"]
    assert response_data["created_at"]
    assert "password" not in response_data

    result = await test_db.execute(
        select(User).where(User.email == payload["email"])
    )
    user = result.scalar_one()
    assert user.password_hash != payload["password"]
    assert verify_password(payload["password"], user.password_hash)


@pytest.mark.asyncio
async def test_register_rejects_duplicate_email(client, test_user):
    response = await client.post(
        "/auth/register",
        json=registration_payload(
            username="another_auth_user",
            email=test_user.email,
        ),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}


@pytest.mark.asyncio
async def test_concurrent_duplicate_registration_returns_conflict_and_recovers_sessions(
    test_engine, test_db, monkeypatch
):
    payload = registration_payload(
        username="concurrent_auth_user",
        email="concurrent-auth-test@example.com",
    )
    commit_barrier = asyncio.Barrier(2)
    original_commit = AsyncSession.commit
    commit_attempts = 0

    async def synchronize_real_commits(session, *args, **kwargs):
        nonlocal commit_attempts
        commit_attempts += 1
        await asyncio.wait_for(commit_barrier.wait(), timeout=10)
        return await original_commit(session, *args, **kwargs)

    monkeypatch.setattr(AsyncSession, "commit", synchronize_real_commits)

    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=True,
    )
    session_recovery_counts = []

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
            finally:
                result = await session.execute(
                    select(func.count(User.id)).where(User.email == payload["email"])
                )
                session_recovery_counts.append(result.scalar_one())

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as concurrent_client:
            responses = await asyncio.gather(
                concurrent_client.post("/auth/register", json=payload),
                concurrent_client.post("/auth/register", json=payload),
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert commit_attempts == 2
    assert sorted(response.status_code for response in responses) == [201, 409]
    conflict = next(response for response in responses if response.status_code == 409)
    assert conflict.json() == {"detail": "Email already registered"}

    result = await test_db.execute(
        select(func.count(User.id)).where(User.email == payload["email"])
    )
    assert result.scalar_one() == 1
    assert session_recovery_counts == [1, 1]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["sqlalchemy", "unrelated_unique"])
async def test_register_unrelated_database_failure_remains_server_error_and_rolls_back(
    client, test_db, failure_kind
):
    payload = registration_payload(
        username="database_error_user",
        email="database-error-auth-test@example.com",
    )

    def simulate_database_failure(session, flush_context, instances):
        if failure_kind == "unrelated_unique":
            raise IntegrityError(
                "INSERT INTO unrelated table",
                {},
                SimpleNamespace(
                    sqlstate="23505",
                    constraint_name="unrelated_unique_constraint",
                ),
            )
        raise SQLAlchemyError("Simulated registration database failure")

    event.listen(test_db.sync_session, "before_flush", simulate_database_failure)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        ) as error_client:
            response = await error_client.post("/auth/register", json=payload)
    finally:
        event.remove(test_db.sync_session, "before_flush", simulate_database_failure)

    assert response.status_code == 500
    assert response.status_code != 409
    result = await test_db.execute(
        select(func.count(User.id)).where(User.email == payload["email"])
    )
    assert result.scalar_one() == 0


@pytest.mark.asyncio
async def test_login_returns_usable_bearer_token(client):
    payload = registration_payload()
    registration = await client.post("/auth/register", json=payload)
    assert registration.status_code == 201

    response = await client.post(
        "/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )

    assert response.status_code == 200
    token_data = response.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["access_token"]

    current_user = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert current_user.status_code == 200
    assert current_user.json()["id"] == registration.json()["id"]
    assert current_user.json()["email"] == payload["email"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("email", "password"),
    [
        pytest.param("missing-auth-user@example.com", "CorrectHorseBattery9", id="unknown-email"),
        pytest.param("auth-test@example.com", "IncorrectPassword99", id="incorrect-password"),
    ],
)
async def test_login_rejects_unknown_email_and_incorrect_password(
    client, email, password
):
    payload = registration_payload()
    registration = await client.post("/auth/register", json=payload)
    assert registration.status_code == 201

    response = await client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Email or password is invalid"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "token_kind",
    ["malformed", "expired"],
)
async def test_auth_me_rejects_malformed_and_expired_tokens(client, token_kind):
    if token_kind == "malformed":
        token = "not-a-valid-jwt"
    else:
        token = signed_token(
            {
                "sub": str(uuid.uuid4()),
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            }
        )

    response = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Could not validate credentials"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "claims",
    [
        pytest.param({}, id="missing-subject"),
        pytest.param({"sub": 123}, id="non-string-subject"),
        pytest.param({"sub": ""}, id="empty-subject"),
    ],
)
async def test_auth_me_rejects_invalid_subject_claims(client, claims):
    response = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {signed_token(claims)}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Could not validate credentials"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "subject",
    [
        pytest.param("not-a-uuid", id="non-uuid-subject"),
        pytest.param(str(uuid.uuid4()), id="nonexistent-user"),
    ],
)
async def test_auth_me_rejects_non_uuid_and_nonexistent_user_subjects(
    client, subject
):
    response = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {signed_token({'sub': subject})}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Could not validate credentials"}
