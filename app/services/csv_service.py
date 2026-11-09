
import csv
from io import StringIO
from decimal import Decimal, InvalidOperation
from datetime import datetime, date
from datetime import timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

REQUIRED_COLUMNS = {
    "Date",
    "Transaction Date",
    "Description / Particulars",
    "Cheque No",
    "Debit (Dr)",
    "Credit (Cr)",
    "Balance",
    "Branch"
}


def parse_union_bank_csv(csv_content: str) -> list[dict]:
    if not csv_content.strip():
        raise ValueError("CSV file is empty")

    csv_file = StringIO(csv_content.strip())
    reader = csv.DictReader(csv_file)

    if not reader.fieldnames:
        raise ValueError("CSV headers are missing")

    reader.fieldnames = [
        field.strip() for field in reader.fieldnames
    ]

    headers = set(reader.fieldnames)
    missing_columns = REQUIRED_COLUMNS - headers

    if missing_columns:
        raise ValueError(
            f"Missing required CSV columns: "
            f"{', '.join(sorted(missing_columns))}"
        )

    return [row for row in reader]


def convert_bank_row_to_transaction(row: dict) -> dict:

    def parse_amount(
        value: str | None,
        column_name: str
    ) -> Decimal | None:

        value = str(value or "").strip()

        if not value:
            return None

        try:
            amount = Decimal(value)
        except InvalidOperation:
            raise ValueError(
                f"Invalid amount in {column_name}: {value}"
            )

        if not amount.is_finite():
            raise ValueError(
                f"{column_name} must contain a valid finite amount"
            )

        if amount <= 0:
            raise ValueError(
                f"{column_name} must contain a positive amount"
            )

        decimal_places = amount.as_tuple().exponent

        if not isinstance(decimal_places, int) or decimal_places < -2:
            raise ValueError(
                f"{column_name} cannot have more than 2 decimal places"
            )

        if amount >= Decimal("10000000000"):
            raise ValueError(
                f"{column_name} exceeds the maximum supported amount"
            )

        return amount

    debit_amt = parse_amount(
        row.get("Debit (Dr)"),
        "Debit (Dr)"
    )

    credit_amt = parse_amount(
        row.get("Credit (Cr)"),
        "Credit (Cr)"
    )

    if debit_amt is not None and credit_amt is not None:
        raise ValueError(
            "A transaction cannot have both debit and credit amounts"
        )

    if debit_amt is None and credit_amt is None:
        raise ValueError(
            "A transaction must have either a debit or credit amount"
        )

    if debit_amt is not None:
        transaction_type = "expense"
        amount = debit_amt
    else:
        transaction_type = "income"
        amount = credit_amt

    try:
        transaction_date = datetime.strptime(
            row["Transaction Date"].strip(),
            "%Y-%m-%d"
        ).replace(tzinfo=IST)

    except (ValueError, AttributeError, KeyError):
        raise ValueError(
            "Invalid or missing Transaction Date. Expected YYYY-MM-DD"
        )

    description = (
        row.get("Description / Particulars") or ""
    ).strip() or None

    cheque_number = (
        row.get("Cheque No") or ""
    ).strip()

    external_reference = (
        cheque_number if cheque_number else None
    )

    return {
        "amount": amount,
        "transaction_type": transaction_type,
        "category": "Uncategorized",
        "description": description,
        "transaction_date": transaction_date,
        "merchant": None,
        "source": "csv",
        "external_reference": external_reference
    }


def process_union_bank_csv(csv_content: str) -> dict:
    rows = parse_union_bank_csv(csv_content)

    valid = []
    rejected = []

    for index, row in enumerate(rows, start=2):
        try:
            transaction = convert_bank_row_to_transaction(row)
            valid.append(transaction)

        except ValueError as exc:
            rejected.append({
                "row_number": index,
                "reason": str(exc)
            })

    return {
        "total_rows": len(rows),
        "successful_count": len(valid),
        "rejected_count": len(rejected),
        "valid_transactions": valid,
        "rejected_rows": rejected
    }


def generate_transaction_fingerprint(transaction: dict) -> tuple:

    transaction_date = transaction.get("transaction_date")

    if isinstance(transaction_date, str):
        transaction_date = datetime.fromisoformat(transaction_date)

    if isinstance(transaction_date, datetime):

        if transaction_date.tzinfo is not None:
            transaction_date = transaction_date.astimezone(IST)

        transaction_date = transaction_date.date()

    elif not isinstance(transaction_date, date):
        raise ValueError("Invalid transaction date")

    amount = Decimal(str(transaction.get("amount")))

    transaction_type = (
        transaction.get("transaction_type") or ""
    ).strip().lower()

    description = (
        transaction.get("description") or ""
    ).strip().lower()

    external_reference = (
        transaction.get("external_reference") or ""
    ).strip().lower()

    return (
        transaction_date,
        amount,
        transaction_type,
        description,
        external_reference
    )


def filter_duplicate_transactions(
    incoming_transactions: list[dict],
    existing_fingerprints: set[tuple]
) -> tuple[list[dict], list[dict]]:

    new_transactions = []
    duplicates = []

    for transaction in incoming_transactions:

        fingerprint = generate_transaction_fingerprint(
            transaction
        )

        if fingerprint in existing_fingerprints:
            duplicates.append(transaction)

        else:
            new_transactions.append(transaction)

            # Also detects duplicates within the same CSV.
            existing_fingerprints.add(fingerprint)

    return new_transactions, duplicates


def get_import_candidate_keys(
    transactions: list[dict]
) -> set[tuple]:

    candidate_keys = set()

    for transaction in transactions:
        fingerprint = generate_transaction_fingerprint(
            transaction
        )

        candidate_keys.add((
            fingerprint[0],  # transaction date
            fingerprint[1],  # amount
            fingerprint[2]   # transaction type
        ))

    return candidate_keys