from sqlalchemy.engine import URL, make_url


EXPECTED_TEST_DATABASE_TARGET = {
    "drivername": "postgresql+asyncpg",
    "host": "127.0.0.1",
    "port": 55432,
    "database": "transaction_ledger_test",
    "username": "postgres",
}


def validate_test_database_url(url_value: str | None) -> URL:
    """Parse and fail closed unless the URL targets the isolated pytest database."""
    if not url_value:
        raise RuntimeError("TEST_DATABASE_URL is required for backend tests")

    try:
        parsed_url = make_url(url_value)
    except Exception:
        # Do not chain parser exceptions: their text may include the input URL.
        raise RuntimeError("TEST_DATABASE_URL is malformed; URL details are withheld") from None

    mismatched_fields = [
        field
        for field, expected_value in EXPECTED_TEST_DATABASE_TARGET.items()
        if getattr(parsed_url, field) != expected_value
    ]
    if mismatched_fields:
        fields = ", ".join(mismatched_fields)
        raise RuntimeError(
            "Unsafe TEST_DATABASE_URL target; mismatched fields: " + fields
        )

    return parsed_url
