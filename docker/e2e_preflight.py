"""Fail-closed, connection-free validation for the dedicated E2E database."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


EXPECTED_SCHEME = "postgresql+asyncpg"
EXPECTED_DATABASE_HOST = "e2e-db"
EXPECTED_DATABASE_PORT = 5432
EXPECTED_DATABASE_NAME = "transaction_ledger_e2e"
EXPECTED_DATABASE_USER = "ledger_e2e"
EXPECTED_SECRET_LENGTH = 64
HEX_SECRET_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


class PreflightError(ValueError):
    """Raised when E2E database configuration is missing or unsafe."""


@dataclass(frozen=True)
class DatabaseTarget:
    scheme: str
    username: str
    password: str
    host: str
    port: int
    database: str

    @property
    def identity(self) -> tuple[str, str, str, int, str]:
        return (
            self.scheme,
            self.username,
            self.host,
            self.port,
            self.database,
        )


def parse_database_target(variable: str, value: str | None) -> DatabaseTarget:
    if not value:
        raise PreflightError(f"{variable} is missing")

    try:
        parsed = urlsplit(value)
        port = parsed.port
        username = parsed.username
        password = parsed.password
        host = parsed.hostname
    except ValueError as exc:
        raise PreflightError(f"{variable} is malformed") from exc

    database = parsed.path[1:] if parsed.path.startswith("/") else ""
    if (
        parsed.scheme != EXPECTED_SCHEME
        or not username
        or password is None
        or not host
        or port is None
        or not database
        or parsed.query
        or parsed.fragment
    ):
        raise PreflightError(f"{variable} is malformed")

    if username != EXPECTED_DATABASE_USER:
        raise PreflightError(f"{variable} must use the dedicated E2E database user")
    if not HEX_SECRET_PATTERN.fullmatch(password):
        raise PreflightError(f"{variable} must use the E2E-only 64-character hex password")
    if len(set(password)) == 1:
        raise PreflightError(f"{variable} must not use the example password")
    if host != EXPECTED_DATABASE_HOST or port != EXPECTED_DATABASE_PORT:
        raise PreflightError(
            f"{variable} must target the E2E database service "
            f"{EXPECTED_DATABASE_HOST}:{EXPECTED_DATABASE_PORT}"
        )
    if database != EXPECTED_DATABASE_NAME:
        raise PreflightError(
            f"{variable} must target database {EXPECTED_DATABASE_NAME}"
        )

    return DatabaseTarget(
        scheme=parsed.scheme,
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
    )


def validate_database_urls(
    database_url: str | None,
    alembic_database_url: str | None,
) -> tuple[DatabaseTarget, DatabaseTarget]:
    database_target = parse_database_target("DATABASE_URL", database_url)
    alembic_target = parse_database_target(
        "ALEMBIC_DATABASE_URL", alembic_database_url
    )

    if database_target.identity != alembic_target.identity:
        raise PreflightError(
            "DATABASE_URL and ALEMBIC_DATABASE_URL must target the same E2E database"
        )
    if database_target.password != alembic_target.password:
        raise PreflightError(
            "DATABASE_URL and ALEMBIC_DATABASE_URL must use the same E2E credential"
        )

    secret_key = os.environ.get("SECRET_KEY", "")
    if not HEX_SECRET_PATTERN.fullmatch(secret_key):
        raise PreflightError(
            f"SECRET_KEY must be a separate E2E-only {EXPECTED_SECRET_LENGTH}-character hex value"
        )
    if len(set(secret_key)) == 1 or secret_key == database_target.password:
        raise PreflightError("SECRET_KEY must be a distinct, non-example E2E secret")

    return database_target, alembic_target


def main() -> int:
    try:
        target, _ = validate_database_urls(
            os.environ.get("DATABASE_URL"),
            os.environ.get("ALEMBIC_DATABASE_URL"),
        )
    except PreflightError as exc:
        raise SystemExit(f"E2E database preflight failed: {exc}") from None

    print(
        "E2E database preflight passed: "
        f"host={target.host} port={target.port} database={target.database}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
