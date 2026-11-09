
import pytest

from app.services.csv_service import (
    convert_bank_row_to_transaction,
    parse_union_bank_csv,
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


def test_missing_csv_headers_rejected():
    with pytest.raises(ValueError):
        parse_union_bank_csv("Date,Amount\n2026-10-07,850")
