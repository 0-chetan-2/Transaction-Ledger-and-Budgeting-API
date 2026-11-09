
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.analytics import CategoryAnalyticsResponse,MonthlyAnalyticsResponse
from app.services.analytics_service import get_monthly_analytics,get_category_analytics 
from app.schemas.analytics import FinancialSummaryResponse
from app.services.analytics_service import get_financial_summary

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


@router.get("/monthly", response_model=MonthlyAnalyticsResponse)
async def monthly_analytics(
    year: int = Query(..., ge=2000, le=2100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    months = await get_monthly_analytics(
        db=db,
        user_id=current_user.id,
        year=year
    )

    return MonthlyAnalyticsResponse(
        year=year,
        months=months
    )

@router.get("/categories", response_model=CategoryAnalyticsResponse)
async def category_analytics(
    month: int = Query(..., ge=1, le=12),
    year: int = Query(..., ge=2000, le=2100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    categories = await get_category_analytics(
        db=db,
        user_id=current_user.id,
        month=month,
        year=year
    )

    return CategoryAnalyticsResponse(
        month=month,
        year=year,
        categories=categories
    )






@router.get("/summary", response_model=FinancialSummaryResponse)
async def financial_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await get_financial_summary(
        db=db,
        user_id=current_user.id
    )
