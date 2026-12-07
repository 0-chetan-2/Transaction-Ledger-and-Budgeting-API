from starlette.datastructures import Headers
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app import main as main_module
from app.core.config import Settings


def make_settings(**overrides) -> Settings:
    values = {
        "database_url": "postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        "secret_key": "A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_cors_middleware(origins: list[str]) -> CORSMiddleware:
    app = FastAPI()
    main_module.configure_cors(app, origins)
    middleware_config = next(
        middleware
        for middleware in app.user_middleware
        if middleware.cls is CORSMiddleware
    )
    return CORSMiddleware(app=app, **middleware_config.kwargs)


def make_preflight_headers(origin: str) -> Headers:
    return Headers(
        {
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
    )


def test_configured_frontend_origin_is_allowed():
    settings = make_settings(cors_allowed_origins="https://ledger.example")
    middleware = make_cors_middleware(settings.cors_origins)

    assert middleware.is_allowed_origin("https://ledger.example")


def test_multiple_configured_origins_are_allowed():
    settings = make_settings(
        cors_allowed_origins="https://ledger.example,https://admin.example"
    )
    middleware = make_cors_middleware(settings.cors_origins)

    assert middleware.is_allowed_origin("https://ledger.example")
    assert middleware.is_allowed_origin("https://admin.example")


def test_unapproved_origin_is_not_allowed():
    settings = make_settings(cors_allowed_origins="https://ledger.example")
    middleware = make_cors_middleware(settings.cors_origins)

    assert not middleware.is_allowed_origin("https://unapproved.example")


def test_default_development_origin_is_allowed():
    settings = make_settings()
    middleware = make_cors_middleware(settings.cors_origins)

    assert settings.cors_origins == ["http://localhost:5173"]
    assert settings.cors_origins == ["http://localhost:5173"]
    assert middleware.is_allowed_origin("http://localhost:5173")


def test_preflight_allows_credentials_methods_and_authorization_headers():
    settings = make_settings(cors_allowed_origins="http://localhost:5173")
    middleware = make_cors_middleware(settings.cors_origins)

    response = middleware.preflight_response(
        make_preflight_headers("http://localhost:5173")
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert "content-type" in response.headers["access-control-allow-headers"].lower()


def test_preflight_rejects_an_unapproved_origin():
    settings = make_settings(cors_allowed_origins="https://ledger.example")
    middleware = make_cors_middleware(settings.cors_origins)

    response = middleware.preflight_response(
        make_preflight_headers("https://unapproved.example")
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
