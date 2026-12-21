from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, delete
from sqlalchemy.exc import SQLAlchemyError
from typing import Literal
import uuid
import math
from fastapi import Query
from datetime import datetime, time, timedelta
from fastapi import UploadFile, File
from sqlalchemy import text, and_, or_

from app.db.session import get_db
from app.models.transaction import Transaction
from app.schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionListResponse,
    TransactionUpdate,
)
from app.models.user import User
from app.core.dependencies import get_current_user
from app.services.csv_service import (
    process_union_bank_csv,
    generate_transaction_fingerprint,
    filter_duplicate_transactions,
    get_import_candidate_keys,
    IST,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])
MAX_CSV_SIZE = 5 * 1024 * 1024


@router.post(
    "/", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
async def create_transaction(
    transaction_data: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    transaction = Transaction(
        **transaction_data.model_dump(), user_id=current_user.id, source="manual"
    )

    try:
        db.add(transaction)
        await db.commit()
        await db.refresh(transaction)

    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create transaction",
        )

    return transaction


@router.post("/import", status_code=status.HTTP_200_OK)
async def import_transactions(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Validate filename
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported",
        )

    # 2. Read uploaded file
    content = await file.read(MAX_CSV_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty"
        )

    if len(content) > MAX_CSV_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV file exceeds the maximum allowed size of 5 MB",
        )

    # 3. Decode CSV
    try:
        csv_content = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file encoding. Please upload a UTF-8 CSV file",
        )

    # 4. Parse and validate CSV
    try:
        result = process_union_bank_csv(csv_content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    valid_transactions = result["valid_transactions"]

    # 5. Generate candidate keys
    candidate_keys = get_import_candidate_keys(valid_transactions)

    # 6. Acquire advisory lock and query candidate records
    try:
        await db.execute(
            text("SELECT pg_advisory_xact_lock(" "hashtextextended(:user_id, 0))"),
            {"user_id": str(current_user.id)},
        )

        existing_fingerprints = set()

        # Process candidate keys in batches to limit query parameters.
        candidate_key_list = list(candidate_keys)
        batch_size = 200

        for start in range(0, len(candidate_key_list), batch_size):
            batch = candidate_key_list[start : start + batch_size]

            conditions = []

            for transaction_date, amount, transaction_type in batch:
                start_datetime = datetime.combine(
                    transaction_date, time.min, tzinfo=IST
                )

                end_datetime = start_datetime + timedelta(days=1)

                conditions.append(
                    and_(
                        Transaction.transaction_date >= start_datetime,
                        Transaction.transaction_date < end_datetime,
                        Transaction.amount == amount,
                        Transaction.transaction_type == transaction_type,
                    )
                )

            if not conditions:
                continue

            statement = select(Transaction).where(
                Transaction.user_id == current_user.id, or_(*conditions)
            )

            db_result = await db.execute(statement)
            existing_transactions = db_result.scalars().all()

            # 7. Generate full fingerprints for candidates
            for transaction in existing_transactions:
                fingerprint = generate_transaction_fingerprint(
                    {
                        "transaction_date": transaction.transaction_date,
                        "amount": transaction.amount,
                        "transaction_type": transaction.transaction_type,
                        "description": transaction.description,
                        "external_reference": transaction.external_reference,
                    }
                )

                existing_fingerprints.add(fingerprint)

        # 8. Perform exact duplicate filtering
        new_transactions, duplicates = filter_duplicate_transactions(
            valid_transactions, existing_fingerprints
        )

        # 9. Convert new transactions into ORM objects
        transactions_to_insert = [
            Transaction(**transaction_data, user_id=current_user.id)
            for transaction_data in new_transactions
        ]

        # 10. Insert and commit
        if transactions_to_insert:
            db.add_all(transactions_to_insert)

        await db.commit()

    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to import transactions",
        )

    # 11. Return import summary
    return {
        "filename": file.filename,
        "user_id": current_user.id,
        "total_rows": result["total_rows"],
        "successful_count": result["successful_count"],
        "rejected_count": result["rejected_count"],
        "inserted_count": len(transactions_to_insert),
        "duplicate_count": len(duplicates),
        "rejected_rows": result["rejected_rows"],
    }


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(Transaction).where(
        Transaction.id == transaction_id, Transaction.user_id == current_user.id
    )
    result = await db.execute(statement)
    transaction = result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="transaction not found"
        )
    return transaction


@router.get("/", response_model=TransactionListResponse)
async def list_transactions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    category: str | None = Query(default=None),
    transaction_type: Literal["income", "expense"] | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    sort_by: Literal["transaction_date", "created_at"] = Query(
        default="transaction_date"
    ),
):
    offset = (page - 1) * limit
    filters = [Transaction.user_id == current_user.id]
    if category is not None:
        filters.append(Transaction.category == category)

    if transaction_type is not None:
        filters.append(Transaction.transaction_type == transaction_type)

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date cannot be later than end_date",
        )

    if start_date is not None:
        filters.append(Transaction.transaction_date >= start_date)

    if end_date is not None:
        filters.append(Transaction.transaction_date <= end_date)

    count_statement = select(func.count()).select_from(Transaction).where(*filters)
    count_result = await db.execute(count_statement)
    total = count_result.scalar_one()
    total_pages = math.ceil(total / limit)
    
    sort_column = (
        Transaction.created_at
        if sort_by == "created_at"
        else Transaction.transaction_date
    )
    
    statement = (
        select(Transaction)
        .where(*filters)
        .order_by(desc(sort_column), desc(Transaction.id))
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(statement)
    transactions = result.scalars().all()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "transactions": transactions,
    }


@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: uuid.UUID,
    transaction_data: TransactionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(Transaction).where(
        Transaction.user_id == current_user.id, Transaction.id == transaction_id
    )

    result = await db.execute(statement)
    transaction = result.scalar_one_or_none()

    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found"
        )

    update_data = transaction_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided",
        )

    try:
        for field, value in update_data.items():
            setattr(transaction, field, value)

        await db.commit()
        await db.refresh(transaction)

    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update transaction",
        )

    return transaction


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        delete(Transaction)
        .where(
            Transaction.id == transaction_id,
            Transaction.user_id == current_user.id,
        )
        .returning(Transaction.id)
    )

    try:
        result = await db.execute(statement)
        deleted_id = result.scalar_one_or_none()

        if deleted_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found"
            )

        await db.commit()

    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete transaction",
        )
