
from app.services.csv_service import (
    parse_union_bank_csv,
    convert_bank_row_to_transaction,
    process_union_bank_csv
)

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
