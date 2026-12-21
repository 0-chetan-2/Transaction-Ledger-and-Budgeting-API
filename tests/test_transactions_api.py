import asyncio
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.transaction import Transaction
from app.models.user import User


async def create_transaction(client, auth_headers, **overrides):
    payload = {
        "amount": "1250.40",
        "transaction_type": "expense",
        "category": "Food",
        "description": "Lunch",
        "transaction_date": "2026-10-12T12:30:00+05:30",
        "merchant": "Cafe",
    }
    payload.update(overrides)
    return await client.post("/transactions/", headers=auth_headers, json=payload)


@pytest.mark.asyncio
async def test_create_transaction_returns_manual_record_and_it_can_be_read(
    client, auth_headers, test_user
):
    created = await create_transaction(client, auth_headers)

    assert created.status_code == 201
    data = created.json()
    assert data["amount"] == "1250.40"
    assert data["transaction_type"] == "expense"
    assert data["category"] == "Food"
    assert data["description"] == "Lunch"
    assert data["merchant"] == "Cafe"
    assert data["source"] == "manual"
    assert data["user_id"] == str(test_user.id)
    assert data["external_reference"] is None
    assert data["created_at"]

    retrieved = await client.get(
        f"/transactions/{data['id']}", headers=auth_headers
    )
    assert retrieved.status_code == 200
    assert retrieved.json() == data


@pytest.mark.asyncio
async def test_list_transactions_filters_and_reports_pagination(client, auth_headers):
    first = await create_transaction(
        client,
        auth_headers,
        amount="100.00",
        category="Food",
        transaction_date="2026-10-10T10:00:00+05:30",
    )
    await create_transaction(
        client,
        auth_headers,
        amount="200.00",
        transaction_type="income",
        category="Salary",
        transaction_date="2026-10-11T10:00:00+05:30",
    )
    third = await create_transaction(
        client,
        auth_headers,
        amount="300.00",
        category="Food",
        transaction_date="2026-10-12T10:00:00+05:30",
    )

    response = await client.get(
        "/transactions/?category=Food&transaction_type=expense"
        "&start_date=2026-10-10T00:00:00%2B05:30"
        "&end_date=2026-10-12T23:59:59%2B05:30&page=2&limit=1",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert {key: data[key] for key in ("total", "page", "limit", "total_pages")} == {
        "total": 2,
        "page": 2,
        "limit": 1,
        "total_pages": 2,
    }
    assert [item["id"] for item in data["transactions"]] == [first.json()["id"]]
    assert third.json()["category"] == "Food"


@pytest.mark.asyncio
async def test_pagination_first_last_beyond_total_and_limit_bounds(
    client, auth_headers
):
    created = []
    for day in (10, 11, 12):
        created.append(
            await create_transaction(
                client,
                auth_headers,
                transaction_date=f"2026-10-{day}T10:00:00+05:30",
            )
        )

    first_page = await client.get(
        "/transactions/", params={"page": 1, "limit": 2}, headers=auth_headers
    )
    last_page = await client.get(
        "/transactions/", params={"page": 2, "limit": 2}, headers=auth_headers
    )
    beyond_last_page = await client.get(
        "/transactions/", params={"page": 3, "limit": 2}, headers=auth_headers
    )
    minimum_limit = await client.get(
        "/transactions/", params={"page": 1, "limit": 1}, headers=auth_headers
    )
    maximum_limit = await client.get(
        "/transactions/", params={"page": 1, "limit": 100}, headers=auth_headers
    )

    for response in (first_page, last_page, beyond_last_page, minimum_limit, maximum_limit):
        assert response.status_code == 200
        assert response.json()["total"] == 3

    assert first_page.json()["page"] == 1
    assert first_page.json()["limit"] == 2
    assert first_page.json()["total_pages"] == 2
    assert [item["id"] for item in first_page.json()["transactions"]] == [
        created[2].json()["id"],
        created[1].json()["id"],
    ]

    assert last_page.json()["page"] == 2
    assert last_page.json()["total_pages"] == 2
    assert [item["id"] for item in last_page.json()["transactions"]] == [
        created[0].json()["id"]
    ]
    assert beyond_last_page.json()["transactions"] == []
    assert minimum_limit.json()["limit"] == 1
    assert minimum_limit.json()["total_pages"] == 3
    assert len(minimum_limit.json()["transactions"]) == 1
    assert maximum_limit.json()["limit"] == 100
    assert maximum_limit.json()["total_pages"] == 1
    assert len(maximum_limit.json()["transactions"]) == 3


@pytest.mark.asyncio
async def test_unmatched_filter_returns_empty_page_metadata(client, auth_headers):
    response = await client.get(
        "/transactions/",
        params={"category": "No matching category", "page": 1, "limit": 10},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "page": 1,
        "limit": 10,
        "total_pages": 0,
        "transactions": [],
    }


@pytest.mark.asyncio
async def test_date_filters_include_exact_start_and_end_boundaries(
    client, auth_headers
):
    before_start = await create_transaction(
        client,
        auth_headers,
        transaction_date="2026-10-10T09:59:59+05:30",
    )
    at_start = await create_transaction(
        client,
        auth_headers,
        transaction_date="2026-10-10T10:00:00+05:30",
    )
    at_end = await create_transaction(
        client,
        auth_headers,
        transaction_date="2026-10-10T11:00:00+05:30",
    )
    after_end = await create_transaction(
        client,
        auth_headers,
        transaction_date="2026-10-10T11:00:01+05:30",
    )

    response = await client.get(
        "/transactions/",
        params={
            "start_date": "2026-10-10T10:00:00+05:30",
            "end_date": "2026-10-10T11:00:00+05:30",
            "limit": 10,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert {item["id"] for item in response.json()["transactions"]} == {
        at_start.json()["id"],
        at_end.json()["id"],
    }
    assert before_start.json()["id"] not in {
        item["id"] for item in response.json()["transactions"]
    }
    assert after_end.json()["id"] not in {
        item["id"] for item in response.json()["transactions"]
    }


@pytest.mark.asyncio
async def test_inclusive_ist_day_filter_covers_microseconds_and_excludes_next_midnight(
    client, auth_headers
):
    included_dates = (
        "2026-04-10T00:00:00+05:30",
        "2026-04-09T18:30:00+00:00",  # Same instant as IST midnight.
        "2026-04-10T12:30:00+05:30",
        "2026-04-10T23:59:59+05:30",
        "2026-04-10T23:59:59.500000+05:30",
        "2026-04-10T23:59:59.999999+05:30",
    )
    included_ids = set()
    for transaction_date in included_dates:
        created = await create_transaction(
            client,
            auth_headers,
            category="Food",
            transaction_type="expense",
            transaction_date=transaction_date,
        )
        assert created.status_code == 201
        included_ids.add(created.json()["id"])

    before_ist_day = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_type="expense",
        transaction_date="2026-04-09T18:29:59.999999+00:00",
    )
    next_ist_day = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_type="expense",
        transaction_date="2026-04-10T18:30:00+00:00",  # Next IST midnight.
    )
    other_category = await create_transaction(
        client,
        auth_headers,
        category="Travel",
        transaction_type="expense",
        transaction_date="2026-04-10T23:59:59.999999+05:30",
    )
    income = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_type="income",
        transaction_date="2026-04-10T12:30:00+05:30",
    )

    response = await client.get(
        "/transactions/",
        params={
            "category": "Food",
            "transaction_type": "expense",
            "start_date": "2026-04-10T00:00:00+05:30",
            "end_date": "2026-04-10T23:59:59.999999+05:30",
            "page": 1,
            "limit": 100,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == len(included_ids)
    assert {item["id"] for item in response.json()["transactions"]} == included_ids
    assert before_ist_day.json()["id"] not in included_ids
    assert next_ist_day.json()["id"] not in included_ids
    assert other_category.json()["id"] not in included_ids
    assert income.json()["id"] not in included_ids


@pytest.mark.asyncio
async def test_month_end_filter_includes_postgres_precision_and_excludes_next_month(
    client, auth_headers
):
    included = []
    for transaction_date in (
        "2026-10-31T23:59:59+05:30",
        "2026-10-31T23:59:59.500000+05:30",
        "2026-10-31T23:59:59.999999+05:30",
    ):
        response = await create_transaction(
            client,
            auth_headers,
            category="Food",
            transaction_date=transaction_date,
        )
        assert response.status_code == 201
        included.append(response.json()["id"])

    next_month = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_date="2026-11-01T00:00:00+05:30",
    )
    other_category = await create_transaction(
        client,
        auth_headers,
        category="Travel",
        transaction_date="2026-10-31T23:59:59.999999+05:30",
    )

    response = await client.get(
        "/transactions/",
        params={
            "category": "Food",
            "start_date": "2026-10-01T00:00:00+05:30",
            "end_date": "2026-10-31T23:59:59.999999+05:30",
            "limit": 100,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    returned_ids = {item["id"] for item in response.json()["transactions"]}
    assert returned_ids == set(included)
    assert next_month.json()["id"] not in returned_ids
    assert other_category.json()["id"] not in returned_ids


@pytest.mark.asyncio
async def test_ist_budget_period_filters_include_boundaries_and_only_food_expenses(
    client, auth_headers
):
    included = []
    for transaction_date in (
        "2026-01-01T00:00:00+05:30",
        "2025-12-31T18:30:00+00:00",  # Same instant as IST month start.
        "2026-01-31T23:59:59.999999+05:30",
    ):
        response = await create_transaction(
            client,
            auth_headers,
            category="Food",
            transaction_type="expense",
            transaction_date=transaction_date,
        )
        assert response.status_code == 201
        included.append(response.json()["id"])

    next_month = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_type="expense",
        transaction_date="2026-02-01T00:00:00+05:30",
    )
    other_category = await create_transaction(
        client,
        auth_headers,
        category="Travel",
        transaction_type="expense",
        transaction_date="2026-01-31T23:59:59.999999+05:30",
    )
    income = await create_transaction(
        client,
        auth_headers,
        category="Food",
        transaction_type="income",
        transaction_date="2026-01-15T12:00:00+05:30",
    )

    response = await client.get(
        "/transactions/",
        params={
            "category": "Food",
            "transaction_type": "expense",
            "start_date": "2026-01-01T00:00:00+05:30",
            "end_date": "2026-01-31T23:59:59.999999+05:30",
            "limit": 100,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    returned_ids = {item["id"] for item in response.json()["transactions"]}
    assert returned_ids == set(included)
    assert next_month.json()["id"] not in returned_ids
    assert other_category.json()["id"] not in returned_ids
    assert income.json()["id"] not in returned_ids


@pytest.mark.asyncio
async def test_list_transactions_defaults_to_newest_transaction_date(client, auth_headers):
    older = await create_transaction(
        client, auth_headers, transaction_date="2026-10-10T10:00:00+05:30"
    )
    newer = await create_transaction(
        client, auth_headers, transaction_date="2026-10-12T10:00:00+05:30"
    )

    response = await client.get("/transactions/", headers=auth_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["transactions"]] == [
        newer.json()["id"],
        older.json()["id"],
    ]


@pytest.mark.asyncio
async def test_list_transactions_can_sort_by_creation_time(
    client, auth_headers, test_db, test_user
):
    created_first = Transaction(
        user_id=test_user.id,
        amount=Decimal("10.00"),
        transaction_type="expense",
        category="Food",
        transaction_date=datetime(2026, 10, 12, tzinfo=timezone.utc),
        source="manual",
        created_at=datetime(2026, 10, 12, tzinfo=timezone.utc),
    )
    created_second = Transaction(
        user_id=test_user.id,
        amount=Decimal("20.00"),
        transaction_type="expense",
        category="Food",
        transaction_date=datetime(2026, 10, 10, tzinfo=timezone.utc),
        source="manual",
        created_at=datetime(2026, 10, 13, tzinfo=timezone.utc),
    )
    test_db.add_all([created_first, created_second])
    await test_db.commit()
    await test_db.refresh(created_first)
    await test_db.refresh(created_second)

    response = await client.get(
        "/transactions/?sort_by=created_at", headers=auth_headers
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["transactions"]] == [
        str(created_second.id),
        str(created_first.id),
    ]


@pytest.mark.asyncio
async def test_equal_sort_values_use_descending_id_as_deterministic_tiebreaker(
    client, auth_headers, test_db, test_user
):
    tied_date = datetime(2026, 10, 12, tzinfo=timezone.utc)
    transactions = [
        Transaction(
            id=uuid.UUID(int=transaction_id),
            user_id=test_user.id,
            amount=Decimal("10.00"),
            transaction_type="expense",
            category="Food",
            transaction_date=tied_date,
            created_at=tied_date,
            source="manual",
        )
        for transaction_id in (1, 2)
    ]
    test_db.add_all(transactions)
    await test_db.commit()

    default_sort = await client.get("/transactions/", headers=auth_headers)
    created_at_sort = await client.get(
        "/transactions/?sort_by=created_at", headers=auth_headers
    )
    expected_ids = [str(transactions[1].id), str(transactions[0].id)]

    assert default_sort.status_code == 200
    assert created_at_sort.status_code == 200
    assert [item["id"] for item in default_sort.json()["transactions"]] == expected_ids
    assert [item["id"] for item in created_at_sort.json()["transactions"]] == expected_ids


@pytest.mark.asyncio
async def test_list_transactions_rejects_invalid_paging_sort_and_date_range(
    client, auth_headers
):
    for query in (
        "page=0",
        "page=-1",
        "limit=0",
        "limit=101",
        "sort_by=amount",
        "start_date=2026-10-12T00:00:00%2B05:30"
        "&end_date=2026-10-10T00:00:00%2B05:30",
    ):
        response = await client.get(f"/transactions/?{query}", headers=auth_headers)
        assert response.status_code == 422, query


@pytest.mark.asyncio
async def test_update_transaction_applies_partial_fields_and_preserves_other_values(
    client, auth_headers
):
    created = await create_transaction(client, auth_headers)
    transaction_id = created.json()["id"]

    updated = await client.put(
        f"/transactions/{transaction_id}",
        headers=auth_headers,
        json={"amount": "99.95", "description": None},
    )

    assert updated.status_code == 200
    data = updated.json()
    assert data["amount"] == "99.95"
    assert data["description"] is None
    assert data["category"] == "Food"
    assert data["transaction_type"] == "expense"
    assert data["source"] == "manual"


@pytest.mark.asyncio
async def test_single_field_update_preserves_decimal_amount(client, auth_headers):
    created = await create_transaction(client, auth_headers, amount="1250.40")

    response = await client.put(
        f"/transactions/{created.json()['id']}",
        headers=auth_headers,
        json={"category": "Travel"},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Travel"
    assert response.json()["amount"] == "1250.40"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_update",
    [
        pytest.param({"amount": "0.00"}, id="zero-amount"),
        pytest.param({"amount": "12.345"}, id="overprecision"),
        pytest.param({"transaction_type": "transfer"}, id="invalid-type"),
        pytest.param({"category": ""}, id="empty-category"),
        pytest.param({"description": "x" * 1001}, id="long-description"),
        pytest.param({"transaction_date": "not-a-date"}, id="invalid-date"),
    ],
)
async def test_update_rejects_invalid_values(client, auth_headers, invalid_update):
    created = await create_transaction(client, auth_headers)

    response = await client.put(
        f"/transactions/{created.json()['id']}",
        headers=auth_headers,
        json=invalid_update,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_transaction_rejects_empty_body_and_null_required_fields(
    client, auth_headers
):
    created = await create_transaction(client, auth_headers)
    transaction_id = created.json()["id"]

    empty = await client.put(
        f"/transactions/{transaction_id}", headers=auth_headers, json={}
    )
    null_amount = await client.put(
        f"/transactions/{transaction_id}",
        headers=auth_headers,
        json={"amount": None},
    )

    assert empty.status_code == 422
    assert null_amount.status_code == 422


@pytest.mark.asyncio
async def test_delete_transaction_returns_204_and_record_is_gone(
    client, auth_headers, test_db
):
    created = await create_transaction(client, auth_headers)
    transaction_id = uuid.UUID(created.json()["id"])

    deleted = await client.delete(
        f"/transactions/{transaction_id}", headers=auth_headers
    )

    assert deleted.status_code == 204
    assert deleted.content == b""
    result = await test_db.execute(
        select(Transaction).where(Transaction.id == transaction_id)
    )
    assert result.scalar_one_or_none() is None

    get_response = await client.get(
        f"/transactions/{transaction_id}", headers=auth_headers
    )
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_transaction_item_routes_return_404_for_missing_id(client, auth_headers):
    missing_id = uuid.uuid4()

    get_response = await client.get(
        f"/transactions/{missing_id}", headers=auth_headers
    )
    update_response = await client.put(
        f"/transactions/{missing_id}",
        headers=auth_headers,
        json={"category": "Travel"},
    )
    delete_response = await client.delete(
        f"/transactions/{missing_id}", headers=auth_headers
    )

    assert get_response.status_code == 404
    assert update_response.status_code == 404
    assert delete_response.status_code == 404


@pytest.mark.asyncio
async def test_transaction_routes_require_authentication(client):
    transaction_id = uuid.uuid4()
    responses = [
        await client.post(
            "/transactions/",
            json={
                "amount": "10.00",
                "transaction_type": "expense",
                "category": "Food",
                "transaction_date": "2026-10-12T12:30:00+05:30",
            },
        ),
        await client.get("/transactions/"),
        await client.get(f"/transactions/{transaction_id}"),
        await client.put(
            f"/transactions/{transaction_id}", json={"category": "Travel"}
        ),
        await client.delete(f"/transactions/{transaction_id}"),
    ]

    assert [response.status_code for response in responses] == [401] * 5


@pytest.mark.asyncio
async def test_user_cannot_read_update_or_delete_another_users_transaction(
    client, auth_headers, test_db
):
    created = await create_transaction(client, auth_headers)
    owner_id = created.json()["user_id"]
    other_user = User(
        username="otheruser",
        email="otheruser@example.com",
        password_hash="unused-test-hash",
    )
    test_db.add(other_user)
    await test_db.commit()
    await test_db.refresh(other_user)
    other_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(other_user.id)})}"
    }

    get_response = await client.get(
        f"/transactions/{created.json()['id']}", headers=other_headers
    )
    list_response = await client.get(
        "/transactions/",
        params={
            "category": "Food",
            "start_date": "2026-10-12T00:00:00+05:30",
            "end_date": "2026-10-12T23:59:59+05:30",
            "page": 1,
            "limit": 1,
        },
        headers=other_headers,
    )
    update_response = await client.put(
        f"/transactions/{created.json()['id']}",
        headers=other_headers,
        json={"category": "Travel"},
    )
    delete_response = await client.delete(
        f"/transactions/{created.json()['id']}", headers=other_headers
    )

    assert get_response.status_code == 404
    assert list_response.status_code == 200
    assert list_response.json() == {
        "total": 0,
        "page": 1,
        "limit": 1,
        "total_pages": 0,
        "transactions": [],
    }
    assert update_response.status_code == 404
    assert delete_response.status_code == 404
    assert created.json()["user_id"] == owner_id


@pytest.mark.asyncio
async def test_create_transaction_rejects_invalid_amount_type_and_category(
    client, auth_headers
):
    base = {
        "amount": "10.00",
        "transaction_type": "expense",
        "category": "Food",
        "transaction_date": "2026-10-12T12:30:00+05:30",
    }

    for invalid in (
        {"amount": "0.00"},
        {"amount": "-1.00"},
        {"amount": "1.001"},
        {"amount": "10000000000.00"},
        {"transaction_type": "transfer"},
        {"category": ""},
        {"category": "x" * 101},
        {"description": "x" * 1001},
        {"transaction_date": "not-a-date"},
    ):
        response = await client.post(
            "/transactions/", headers=auth_headers, json={**base, **invalid}
        )
        assert response.status_code == 422, invalid


@pytest.mark.asyncio
async def test_create_transaction_preserves_decimal_at_supported_maximum(
    client, auth_headers
):
    response = await create_transaction(
        client,
        auth_headers,
        amount="9999999999.99",
    )

    assert response.status_code == 201
    assert response.json()["amount"] == "9999999999.99"


@pytest.mark.asyncio
async def test_sequential_delete_transaction_returns_204_then_404(
    client, auth_headers
):
    created = await create_transaction(client, auth_headers)
    transaction_id = created.json()["id"]

    first = await client.delete(
        f"/transactions/{transaction_id}", headers=auth_headers
    )
    second = await client.delete(
        f"/transactions/{transaction_id}", headers=auth_headers
    )

    assert first.status_code == 204
    assert second.status_code == 404
    assert second.json() == {"detail": "Transaction not found"}


@pytest.mark.asyncio
async def test_concurrent_delete_transaction_returns_single_204_and_404(
    concurrent_client, auth_headers
):
    created = await create_transaction(concurrent_client, auth_headers)
    transaction_id = created.json()["id"]

    responses = await asyncio.gather(
        concurrent_client.delete(
            f"/transactions/{transaction_id}", headers=auth_headers
        ),
        concurrent_client.delete(
            f"/transactions/{transaction_id}", headers=auth_headers
        ),
    )

    assert sorted(response.status_code for response in responses) == [204, 404]
    get_response = await concurrent_client.get(
        f"/transactions/{transaction_id}", headers=auth_headers
    )
    assert get_response.status_code == 404
