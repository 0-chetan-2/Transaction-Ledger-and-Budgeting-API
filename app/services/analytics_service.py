
import uuid
from decimal import Decimal
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func, case, extract
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction
from app.schemas.analytics import MonthlyAnalyticsItem,CategoryAnalyticsItem,FinancialSummaryResponse


REPORTING_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


async def get_monthly_analytics(
    db: AsyncSession,
    user_id: uuid.UUID,
    year: int
) -> list[MonthlyAnalyticsItem]:
    start_date = datetime(year, 1, 1, tzinfo=REPORTING_TIMEZONE).astimezone(
        timezone.utc
    )
    end_date = datetime(year + 1, 1, 1, tzinfo=REPORTING_TIMEZONE).astimezone(
        timezone.utc
    )

    reporting_transaction_date = func.timezone(
        "Asia/Kolkata", Transaction.transaction_date
    )
    month_expression = extract(
        "month", reporting_transaction_date
    )

    income_expression = func.sum(
        case(
            (Transaction.transaction_type == "income", Transaction.amount),
            else_=Decimal("0.00")
        )
    )

    expense_expression = func.sum(
        case(
            (Transaction.transaction_type == "expense", Transaction.amount),
            else_=Decimal("0.00")
        )
    )

    query = (
        select(
            month_expression.label("month"),
            income_expression.label("income"),
            expense_expression.label("expenses")
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= start_date,
            Transaction.transaction_date < end_date
        )
        .group_by(month_expression)
        .order_by(month_expression)
    )

    result = await db.execute(query)
    rows = result.all()

    analytics = []

    for row in rows:
        income = row.income or Decimal("0.00")
        expenses = row.expenses or Decimal("0.00")

        analytics.append(
            MonthlyAnalyticsItem(
                month=int(row.month),
                income=income,
                expenses=expenses,
                balance=income - expenses
            )
        )

    return analytics


async def get_category_analytics(
    db: AsyncSession,
    user_id: uuid.UUID,
    month: int,
    year: int
) -> list[CategoryAnalyticsItem]:

    reporting_transaction_date = func.timezone(
        "Asia/Kolkata", Transaction.transaction_date
    )
    query = (
        select(
            Transaction.category.label("category"),
            func.sum(Transaction.amount).label("total")
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense",
            extract("month", reporting_transaction_date) == month,
            extract("year", reporting_transaction_date) == year
        )
        .group_by(Transaction.category)
        .order_by(func.sum(Transaction.amount).desc())
    )

    result = await db.execute(query)
    rows = result.all()

    categories = []

    for row in rows:
        categories.append(
            CategoryAnalyticsItem(
                category=row.category,
                total=row.total or Decimal("0.00")
            )
        )

    return categories


async def get_financial_summary(
    db: AsyncSession,
    user_id: uuid.UUID
) -> FinancialSummaryResponse:

    income_expression = func.sum(
        case(
            (Transaction.transaction_type == "income", Transaction.amount),
            else_=Decimal("0.00")
        )
    )

    expense_expression = func.sum(
        case(
            (Transaction.transaction_type == "expense", Transaction.amount),
            else_=Decimal("0.00")
        )
    )

    query = (
        select(
            income_expression.label("total_income"),
            expense_expression.label("total_expenses")
        )
        .where(Transaction.user_id == user_id)
    )

    result = await db.execute(query)
    row = result.one()

    total_income = row.total_income or Decimal("0.00")
    total_expenses = row.total_expenses or Decimal("0.00")

    return FinancialSummaryResponse(
        total_income=total_income,
        total_expenses=total_expenses,
        net_balance=total_income - total_expenses
    )
