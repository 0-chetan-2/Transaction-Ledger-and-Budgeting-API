from fastapi import APIRouter,Depends,status,HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select,desc,func
from sqlalchemy.exc import SQLAlchemyError
from typing import Literal
import uuid
import math
from fastapi import Query
from datetime import datetime
from fastapi import UploadFile, File
from sqlalchemy import text

from app.db.session import get_db
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate,TransactionResponse,TransactionListResponse,TransactionUpdate
from app.models.user import User
from app.core.dependencies import get_current_user
from app.services.csv_service import (
    process_union_bank_csv,
    generate_transaction_fingerprint,
    filter_duplicate_transactions
)

router=APIRouter(prefix="/transactions",tags=["Transactions"])
MAX_CSV_SIZE = 5 * 1024 * 1024


@router.post("/",response_model=TransactionResponse,status_code=status.HTTP_201_CREATED)
async def create_transaction(transaction_data:TransactionCreate,db:AsyncSession=Depends(get_db),current_user:User=Depends(get_current_user)):
    transaction=Transaction(**transaction_data.model_dump(),user_id=current_user.id,source="manual")
    db.add(transaction)
    await db.commit()
    await db.refresh(transaction)
    return transaction




@router.post("/import", status_code=status.HTTP_200_OK)
async def import_transactions(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Validate filename
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported"
        )

    # 2. Read uploaded file
    content = await file.read(MAX_CSV_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_CSV_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV file exceeds the maximum allowed size of 5 MB"
        )

    # 3. Decode CSV content
    try:
        csv_content = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file encoding. Please upload a UTF-8 CSV file"
        )

    # 4. Process CSV
    try:
        result = process_union_bank_csv(csv_content)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )

    # 5. Acquire lock and process database operations
    try:
        await db.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtextextended(:user_id, 0))"
            ),
            {"user_id": str(current_user.id)}
        )

        # 6. Fetch existing transactions for current user
        statement = select(Transaction).where(
            Transaction.user_id == current_user.id
        )

        db_result = await db.execute(statement)
        existing_transactions = db_result.scalars().all()

        # 7. Generate existing fingerprints
        existing_fingerprints = {
            generate_transaction_fingerprint({
                "transaction_date": transaction.transaction_date,
                "amount": transaction.amount,
                "transaction_type": transaction.transaction_type,
                "description": transaction.description,
                "external_reference": transaction.external_reference
            })
            for transaction in existing_transactions
        }

        # 8. Filter duplicate transactions
        valid_transactions = result["valid_transactions"]

        new_transactions, duplicates = filter_duplicate_transactions(
            valid_transactions,
            existing_fingerprints
        )

        # 9. Convert new transactions into ORM objects
        transactions_to_insert = [
            Transaction(
                **transaction_data,
                user_id=current_user.id
            )
            for transaction_data in new_transactions
        ]

        # 10. Insert new transactions
        if transactions_to_insert:
            db.add_all(transactions_to_insert)

        # Commit even if every row is a duplicate.
        # This releases the transaction-scoped advisory lock.
        await db.commit()

    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to import transactions"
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
        "rejected_rows": result["rejected_rows"]
    }


@router.get("/{transaction_id}",response_model=TransactionResponse)
async def get_transaction(transaction_id:uuid.UUID,db:AsyncSession=Depends(get_db),current_user: User=Depends(get_current_user)):
    statement=select(Transaction).where(Transaction.id==transaction_id,Transaction.user_id==current_user.id)
    result=await db.execute(statement)
    transaction=result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail='transaction not found')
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
    end_date: datetime | None = Query(default=None)
):
    offset=(page-1)*limit
    filters=[Transaction.user_id==current_user.id]
    if category is not None:
        filters.append(Transaction.category == category)

    if transaction_type is not None:
        filters.append(Transaction.transaction_type == transaction_type)
        
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date cannot be later than end_date"
        )

    if start_date is not None:
        filters.append(Transaction.transaction_date >= start_date)

    if end_date is not None:
        filters.append(Transaction.transaction_date <= end_date)
    
    count_statement = select(func.count()).select_from(Transaction).where(*filters)
    count_result = await db.execute(count_statement)
    total = count_result.scalar_one()
    total_pages = math.ceil(total / limit)
    statement = (
        select(Transaction)
        .where(*filters)
        .order_by(desc(Transaction.transaction_date),desc(Transaction.id))
        .limit(limit)
        .offset(offset)
    )
    result=await db.execute(statement)
    transactions=result.scalars().all()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "transactions": transactions
    }

@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: uuid.UUID,
    transaction_data: TransactionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Find transaction using transaction_id
    #    AND current_user.id
    statement=select(Transaction).where(Transaction.user_id==current_user.id,Transaction.id==transaction_id)
    # 2. Execute query and retrieve transaction
    result=await db.execute(statement)
    # 3. If transaction doesn't exist, raise HTTP 404
    transaction=result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail='transaction not found')
    # 4. Extract supplied fields using model_dump(exclude_unset=True)
    update_data = transaction_data.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided"
        )
    # 5. Update the ORM object using setattr()
    for field, value in update_data.items():
        setattr(transaction, field, value)
    # 6. Commit changes
    await db.commit()
    # 7. Refresh transaction
    await db.refresh(transaction)
    # 8. Return transaction
    return transaction


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_transaction(
    transaction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Implement the logic here
    statement=select(Transaction).where(Transaction.id==transaction_id,Transaction.user_id==current_user.id)
    result=await db.execute(statement)
    transaction=result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail='transaction not found')
    await db.delete(transaction)
    await db.commit()
    
