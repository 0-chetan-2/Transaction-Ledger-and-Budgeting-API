
from app.services.csv_service import (
    parse_union_bank_csv,
    convert_bank_row_to_transaction,
    process_union_bank_csv
)
import pytest

SAMPLE_CSV = """Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch
2026-10-01,2026-10-01,UPI/P2P/AMAZON PAY,,1500.00,,45230.50,HYDERABAD
2026-10-03,2026-10-03,SALARY/NEFT/OCT2026,,,55000.00,100230.50,HYDERABAD
"""


def test_parse_csv():
    rows = parse_union_bank_csv(SAMPLE_CSV)

    assert len(rows) == 2


def test_convert_expense_transaction():
    rows = parse_union_bank_csv(SAMPLE_CSV)

    transaction = convert_bank_row_to_transaction(rows[0])

    assert transaction["amount"] == 1500
    assert transaction["transaction_type"] == "expense"
    assert transaction["category"] == "Uncategorized"
    assert transaction["source"] == "csv"


def test_convert_income_transaction():
    rows = parse_union_bank_csv(SAMPLE_CSV)

    transaction = convert_bank_row_to_transaction(rows[1])

    assert transaction["amount"] == 55000
    assert transaction["transaction_type"] == "income"


def test_process_csv_summary():
    result = process_union_bank_csv(SAMPLE_CSV)

    assert result["total_rows"] == 2
    assert result["successful_count"] == 2
    assert result["rejected_count"] == 0


def test_parse_empty_csv_rejects_empty_input():
    with pytest.raises(ValueError, match="CSV file is empty"):
        parse_union_bank_csv(" \n\t ")


def test_header_only_csv_has_no_transactions():
    header = SAMPLE_CSV.splitlines()[0]

    assert parse_union_bank_csv(header) == []
    result = process_union_bank_csv(header)
    assert result["total_rows"] == 0
    assert result["successful_count"] == 0
    assert result["rejected_count"] == 0


def test_misspelled_required_header_is_rejected():
    csv_content = SAMPLE_CSV.replace("Transaction Date", "Transacton Date", 1)

    with pytest.raises(ValueError, match="Transaction Date"):
        parse_union_bank_csv(csv_content)


def test_extra_irrelevant_column_is_preserved_but_does_not_break_conversion():
    csv_content = SAMPLE_CSV.replace(
        "Branch\n",
        "Branch,Internal Note\n",
        1,
    ).replace(
        "HYDERABAD\n",
        "HYDERABAD,ignored value\n",
        1,
    )

    row = parse_union_bank_csv(csv_content)[0]
    converted = convert_bank_row_to_transaction(row)

    assert row["Internal Note"] == "ignored value"
    assert converted["amount"].as_tuple().exponent == -2
    assert converted["transaction_type"] == "expense"


def test_empty_rows_between_transactions_are_ignored():
    header, first, second = SAMPLE_CSV.strip().splitlines()
    csv_content = "\n".join((header, first, "", second))

    result = process_union_bank_csv(csv_content)

    assert result["total_rows"] == 2
    assert result["successful_count"] == 2
    assert result["rejected_count"] == 0
