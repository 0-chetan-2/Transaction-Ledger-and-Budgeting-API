from fastapi import Query
from sqlalchemy import select, desc, asc
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import uuid

from app.models.user import User
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.budget import Budget
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetResponse,BudgetUpdate
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.post(
    "/",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_budget(
    budget_data: BudgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Create Budget ORM object
    budget = Budget(
        **budget_data.model_dump(),
        user_id=current_user.id
    )

    # 2. Add to database
    db.add(budget)

    # 3. Commit and handle duplicate budget
    try:
        await db.commit()
        await db.refresh(budget)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A budget already exists for this category and period"
        )

    # 4. Return created budget
    return budget





@router.get("/", response_model=list[BudgetResponse])
async def list_budgets(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Base query: only current user's budgets
    filters = [Budget.user_id == current_user.id]

    # 2. Apply optional filters
    if month is not None:
        filters.append(Budget.month == month)

    if year is not None:
        filters.append(Budget.year == year)

    # 3. Build query with ordering
    statement = (
        select(Budget)
        .where(*filters)
        .order_by(
            desc(Budget.year),
            desc(Budget.month),
            asc(Budget.category)
        )
    )

    # 4. Execute query
    result = await db.execute(statement)

    # 5. Retrieve budget objects
    budgets = result.scalars().all()

    return budgets

@router.get("/{budget_id}", response_model=BudgetResponse)
async def get_budget(
    budget_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    statement = select(Budget).where(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    )

    result = await db.execute(statement)
    budget = result.scalar_one_or_none()

    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    return budget

@router.put("/{budget_id}", response_model=BudgetResponse)
async def update_budget(
    budget_id: uuid.UUID,
    budget_data: BudgetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Find budget belonging to current user
    statement = select(Budget).where(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    )

    result = await db.execute(statement)
    budget = result.scalar_one_or_none()

    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    # 2. Extract only fields supplied by the user
    update_data = budget_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one field must be provided"
        )

    # 3. Update ORM object
    for field, value in update_data.items():
        setattr(budget, field, value)

    # 4. Commit changes
    try:
        await db.commit()
        await db.refresh(budget)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A budget already exists for this category and period"
        )

    return budget


@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_budget(
    budget_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Find budget belonging to current user
    statement = select(Budget).where(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    )

    result = await db.execute(statement)
    budget = result.scalar_one_or_none()

    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    # 2. Delete budget and commit
    try:
        await db.delete(budget)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete budget",
        )
