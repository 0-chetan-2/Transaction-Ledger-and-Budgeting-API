import pytest

from tests.database_safety import validate_test_database_url


VALID_URL = (
    "postgresql+asyncpg://postgres@127.0.0.1:55432/transaction_ledger_test"
)


def test_accepts_exact_isolated_test_database_target():
    parsed = validate_test_database_url(VALID_URL)

    assert parsed.drivername == "postgresql+asyncpg"
    assert parsed.host == "127.0.0.1"
    assert parsed.port == 55432
    assert parsed.database == "transaction_ledger_test"
    assert parsed.username == "postgres"


@pytest.mark.parametrize(
    ("url", "mismatched_field"),
    [
        (
            "postgresql+psycopg://postgres@127.0.0.1:55432/transaction_ledger_test",
            "drivername",
        ),
        (
            "postgresql+asyncpg://postgres@localhost:55432/transaction_ledger_test",
            "host",
        ),
        (
            "postgresql+asyncpg://postgres@127.0.0.1:5432/transaction_ledger_test",
            "port",
        ),
        (
            "postgresql+asyncpg://postgres@127.0.0.1:55432/transaction_ledger",
            "database",
        ),
        (
            "postgresql+asyncpg://appuser@127.0.0.1:55432/transaction_ledger_test",
            "username",
        ),
    ],
)
def test_rejects_each_mismatched_target_field(url, mismatched_field):
    with pytest.raises(RuntimeError, match=mismatched_field):
        validate_test_database_url(url)


@pytest.mark.parametrize("url", [None, ""])
def test_rejects_missing_test_database_url(url):
    with pytest.raises(RuntimeError, match="required"):
        validate_test_database_url(url)


def test_rejects_malformed_url_without_echoing_input():
    malformed_url = "not-a-url://"

    with pytest.raises(RuntimeError, match="malformed") as error:
        validate_test_database_url(malformed_url)

    assert malformed_url not in str(error.value)
