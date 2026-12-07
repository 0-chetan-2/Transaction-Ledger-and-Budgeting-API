import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(secret_key: str, **overrides) -> Settings:
    values = {
        "database_url": "postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        "secret_key": secret_key,
    }
    values.update(overrides)
    return Settings(
        _env_file=None,
        **values,
    )


def test_settings_accepts_a_strong_secret():
    settings = make_settings("A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7")

    assert settings.secret_key == "A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7"


def test_settings_rejects_a_missing_secret(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            database_url="postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        )

    assert "secret_key" in str(error.value)


def test_settings_rejects_an_empty_secret_without_echoing_it():
    secret = ""

    with pytest.raises(ValidationError) as error:
        make_settings(secret)

    assert "input_value" not in str(error.value)


def test_settings_rejects_a_placeholder_secret_without_echoing_it():
    secret = "your-secret-key-placeholder-value"

    with pytest.raises(ValidationError) as error:
        make_settings(secret)

    assert secret not in str(error.value)


def test_settings_rejects_a_secret_shorter_than_32_bytes():
    with pytest.raises(ValidationError):
        make_settings("short-secret")


def test_settings_accepts_the_e2e_hex_secret_format():
    secret = "0123456789abcdef" * 4

    settings = make_settings(secret)

    assert settings.secret_key == secret


def test_cors_origins_default_to_the_local_development_frontend():
    settings = make_settings("A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7")

    assert settings.cors_origins == ["http://localhost:5173"]


def test_cors_origins_parse_multiple_values_and_trim_whitespace():
    settings = make_settings(
        "A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7",
        cors_allowed_origins=" https://ledger.example , https://admin.example ",
    )

    assert settings.cors_origins == [
        "https://ledger.example",
        "https://admin.example",
    ]


def test_cors_origins_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv(
        "CORS_ALLOWED_ORIGINS",
        "https://ledger.example, https://admin.example",
    )

    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        secret_key="A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7",
    )

    assert settings.cors_origins == [
        "https://ledger.example",
        "https://admin.example",
    ]


@pytest.mark.parametrize(
    "origins",
    [
        "",
        "http://localhost:5173,,https://ledger.example",
        "https://ledger.example/path",
        "*",
        "ftp://ledger.example",
    ],
)
def test_cors_origins_reject_empty_or_malformed_entries(origins):
    with pytest.raises(ValidationError):
        make_settings(
            "A7d9f3c1B5e8H2k6M0p4R8t1V5x9Z3b7",
            cors_allowed_origins=origins,
        )
