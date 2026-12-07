
import pytest
from decimal import Decimal

from app.services.csv_service import (
    convert_bank_row_to_transaction,
    parse_union_bank_csv,
    process_union_bank_csv,
)

VALID_ROW = {
    "Transaction Date": "2026-10-07",
    "Description / Particulars": "Google Pay",
    "Cheque No": "",
    "Debit (Dr)": "850.00",
    "Credit (Cr)": "",
}


def test_both_debit_and_credit_rejected():
    row = VALID_ROW.copy()
    row["Credit (Cr)"] = "500.00"

    with pytest.raises(ValueError):
        convert_bank_row_to_transaction(row)


def test_missing_amount_rejected():
    row = VALID_ROW.copy()
    row["Debit (Dr)"] = ""

    with pytest.raises(ValueError):
        convert_bank_row_to_transaction(row)


def test_negative_amount_rejected():
    row = VALID_ROW.copy()
    row["Debit (Dr)"] = "-850.00"

    with pytest.raises(ValueError):
        convert_bank_row_to_transaction(row)


def test_invalid_date_rejected():
    row = VALID_ROW.copy()
    row["Transaction Date"] = "07-10-2026"

    with pytest.raises(ValueError):
        convert_bank_row_to_transaction(row)


@pytest.mark.parametrize(
    "transaction_date",
    ["2026-02-30", ""],
    ids=["impossible-calendar-date", "empty-date"],
)
def test_impossible_or_empty_transaction_date_rejected(transaction_date):
    row = VALID_ROW.copy()
    row["Transaction Date"] = transaction_date

    with pytest.raises(ValueError, match="Invalid or missing Transaction Date"):
        convert_bank_row_to_transaction(row)


@pytest.mark.parametrize(
    "transaction_date",
    ["2024-02-29", " 2024-02-29 "],
    ids=["valid-leap-day", "surrounding-whitespace"],
)
def test_valid_leap_day_and_surrounding_date_whitespace_are_supported(
    transaction_date,
):
    row = VALID_ROW.copy()
    row["Transaction Date"] = transaction_date

    transaction = convert_bank_row_to_transaction(row)

    assert transaction["transaction_date"].date().isoformat() == "2024-02-29"


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        pytest.param("Debit (Dr)", "0", "positive amount", id="zero-debit"),
        pytest.param("Credit (Cr)", "0", "positive amount", id="zero-credit"),
        pytest.param("Debit (Dr)", "not-a-number", "Invalid amount", id="nonnumeric"),
        pytest.param("Debit (Dr)", "NaN", "finite amount", id="nan"),
        pytest.param("Credit (Cr)", "Infinity", "finite amount", id="infinity"),
        pytest.param("Debit (Dr)", "1.001", "more than 2 decimal places", id="overprecision"),
        pytest.param("Credit (Cr)", "10000000000.00", "maximum supported amount", id="over-maximum"),
    ],
)
def test_invalid_amount_values_are_rejected(column, value, message):
    row = VALID_ROW.copy()
    row["Debit (Dr)"] = ""
    row[column] = value

    with pytest.raises(ValueError, match=message):
        convert_bank_row_to_transaction(row)


@pytest.mark.parametrize(
    ("column", "value", "transaction_type"),
    [
        pytest.param("Debit (Dr)", "12.34", "expense", id="debit-expense"),
        pytest.param("Credit (Cr)", "56.78", "income", id="credit-income"),
    ],
)
def test_valid_debit_and_credit_amounts_preserve_decimal_values(
    column, value, transaction_type
):
    row = VALID_ROW.copy()
    row["Debit (Dr)"] = ""
    row[column] = value

    transaction = convert_bank_row_to_transaction(row)

    assert transaction["amount"] == Decimal(value)
    assert transaction["transaction_type"] == transaction_type


def test_amount_below_supported_maximum_is_accepted():
    row = VALID_ROW.copy()
    row["Debit (Dr)"] = "9999999999.99"

    transaction = convert_bank_row_to_transaction(row)

    assert transaction["amount"] == Decimal("9999999999.99")


def test_short_malformed_data_row_is_reported_as_rejected():
    csv_content = (
        "Date,Transaction Date,Description / Particulars,Cheque No,"
        "Debit (Dr),Credit (Cr),Balance,Branch\n"
        "2026-10-07,2026-10-07,Google Pay"
    )

    result = process_union_bank_csv(csv_content)

    assert result["total_rows"] == 1
    assert result["successful_count"] == 0
    assert result["rejected_count"] == 1
    assert result["rejected_rows"] == [
        {
            "row_number": 2,
            "reason": "A transaction must have either a debit or credit amount",
        }
    ]


def test_missing_csv_headers_rejected():
    with pytest.raises(ValueError):
        parse_union_bank_csv("Date,Amount\n2026-10-07,850")
