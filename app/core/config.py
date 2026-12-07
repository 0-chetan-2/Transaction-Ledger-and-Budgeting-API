import ipaddress
import re
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_cors_origin(origin: str) -> str:
    if not origin or any(character.isspace() for character in origin):
        raise ValueError("CORS_ALLOWED_ORIGINS entries must be non-empty origins")

    try:
        parsed = urlsplit(origin)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError("CORS_ALLOWED_ORIGINS contains a malformed origin") from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or "?" in origin
        or "#" in origin
        or parsed.netloc.endswith(":")
        or port is not None and not 1 <= port <= 65535
    ):
        raise ValueError("CORS_ALLOWED_ORIGINS entries must be valid HTTP(S) origins")

    try:
        ip_address = ipaddress.ip_address(hostname)
    except ValueError:
        try:
            ascii_hostname = hostname.encode("idna").decode("ascii").lower()
        except UnicodeError as exc:
            raise ValueError("CORS_ALLOWED_ORIGINS contains an invalid hostname") from exc

        labels = ascii_hostname.split(".")
        if len(ascii_hostname) > 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label)
            or len(label) > 63
            for label in labels
        ):
            raise ValueError("CORS_ALLOWED_ORIGINS contains an invalid hostname")
        normalized_hostname = ascii_hostname
    else:
        normalized_hostname = ip_address.compressed
        if ip_address.version == 6:
            normalized_hostname = f"[{normalized_hostname}]"

    if (parsed.scheme == "http" and port == 80) or (
        parsed.scheme == "https" and port == 443
    ):
        port = None

    authority = normalized_hostname
    if port is not None:
        authority = f"{authority}:{port}"

    return f"{parsed.scheme}://{authority}"


class Settings(BaseSettings):
    database_url: str
    test_database_url: str | None = None
    benchmark_database_url: str | None = None
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_allowed_origins: str = "http://localhost:5173"

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SECRET_KEY must not be empty")

        normalized = re.sub(r"[^a-z0-9]", "", value.casefold())
        placeholder_values = {
            "changeme",
            "changeit",
            "placeholder",
            "replacewithasecret",
            "secret",
        }
        if (
            normalized in placeholder_values
            or normalized.startswith("yoursecretkey")
            or normalized.startswith("replacewith")
        ):
            raise ValueError("SECRET_KEY must not be a placeholder")

        if len(value.encode("utf-8")) < 32:
            raise ValueError("SECRET_KEY must be at least 32 bytes")

        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_cors_allowed_origins(cls, value: str) -> str:
        entries = value.split(",")
        if not entries or any(not entry.strip() for entry in entries):
            raise ValueError(
                "CORS_ALLOWED_ORIGINS must contain comma-separated origins without empty entries"
            )

        normalized_origins = [normalize_cors_origin(entry.strip()) for entry in entries]
        return ",".join(dict.fromkeys(normalized_origins))

    @property
    def cors_origins(self) -> list[str]:
        return self.cors_allowed_origins.split(",")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


settings = Settings() # type: ignore
