
from datetime import datetime
from decimal import Decimal

from app.services.csv_service import (
    generate_transaction_fingerprint,
    filter_duplicate_transactions,
    get_import_candidate_keys,
)


def create_transaction(description, amount="850.00"):
    return {
        "transaction_date": datetime(2026, 10, 7),
        "amount": Decimal(amount),
        "transaction_type": "expense",
        "description": description,
        "external_reference": None,
    }


def test_fingerprint_generation():
    transaction = create_transaction("Google Pay")

    fingerprint = generate_transaction_fingerprint(transaction)

    assert fingerprint[0].isoformat() == "2026-10-07"
    assert fingerprint[1] == Decimal("850.00")
    assert fingerprint[2] == "expense"


def test_existing_transaction_is_duplicate():
    transaction = create_transaction("Google Pay")

    existing = {
        generate_transaction_fingerprint(transaction)
    }

    new_transactions, duplicates = filter_duplicate_transactions(
        [transaction],
        existing
    )

    assert len(new_transactions) == 0
    assert len(duplicates) == 1


def test_duplicate_inside_same_csv():
    transaction1 = create_transaction("Google Pay")
    transaction2 = create_transaction("Google Pay")

    new_transactions, duplicates = filter_duplicate_transactions(
        [transaction1, transaction2],
        set()
    )

    assert len(new_transactions) == 1
    assert len(duplicates) == 1


def test_different_amount_is_not_duplicate():
    transaction1 = create_transaction("Google Pay", "850.00")
    transaction2 = create_transaction("Google Pay", "950.00")

    new_transactions, duplicates = filter_duplicate_transactions(
        [transaction1, transaction2],
        set()
    )

    assert len(new_transactions) == 2
    assert len(duplicates) == 0


def test_changed_description_is_not_a_duplicate():
    existing_transaction = create_transaction("Google Pay")
    changed_transaction = create_transaction("Google Pay refund")

    new_transactions, duplicates = filter_duplicate_transactions(
        [changed_transaction],
        {generate_transaction_fingerprint(existing_transaction)},
    )

    assert new_transactions == [changed_transaction]
    assert duplicates == []


def test_changed_cheque_reference_is_not_a_duplicate():
    existing_transaction = create_transaction("Google Pay")
    existing_transaction["external_reference"] = "CHEQUE-001"
    changed_transaction = create_transaction("Google Pay")
    changed_transaction["external_reference"] = "CHEQUE-002"

    new_transactions, duplicates = filter_duplicate_transactions(
        [changed_transaction],
        {generate_transaction_fingerprint(existing_transaction)},
    )

    assert new_transactions == [changed_transaction]
    assert duplicates == []

def test_identical_transactions_produce_one_candidate_key():
    transaction1 = create_transaction("Google Pay", "850.00")
    transaction2 = create_transaction("Google Pay", "850.00")

    candidate_keys = get_import_candidate_keys([
        transaction1,
        transaction2
    ])

    assert len(candidate_keys) == 1

def test_different_dates_produce_different_candidate_keys():
    transaction1 = create_transaction("Google Pay", "850.00")

    transaction2 = create_transaction("Google Pay", "850.00")
    transaction2["transaction_date"] = datetime(2026, 10, 8)

    candidate_keys = get_import_candidate_keys([
        transaction1,
        transaction2
    ])

    assert len(candidate_keys) == 2

def test_different_amounts_produce_different_candidate_keys():
    transaction1 = create_transaction("Google Pay", "850.00")
    transaction2 = create_transaction("Google Pay", "950.00")

    candidate_keys = get_import_candidate_keys([
        transaction1,
        transaction2
    ])

    assert len(candidate_keys) == 2

def test_different_transaction_types_produce_different_candidate_keys():
    transaction1 = create_transaction("Google Pay", "850.00")

    transaction2 = create_transaction("Google Pay", "850.00")
    transaction2["transaction_type"] = "income"

    candidate_keys = get_import_candidate_keys([
        transaction1,
        transaction2
    ])

    assert len(candidate_keys) == 2
