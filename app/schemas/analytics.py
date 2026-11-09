
from decimal import Decimal

from pydantic import BaseModel, Field


class MonthlyAnalyticsItem(BaseModel):
    month: int = Field(ge=1, le=12)
    income: Decimal
    expenses: Decimal
    balance: Decimal


class MonthlyAnalyticsResponse(BaseModel):
    year: int
    months: list[MonthlyAnalyticsItem]


class CategoryAnalyticsItem(BaseModel):
    category: str
    total: Decimal


class CategoryAnalyticsResponse(BaseModel):
    month: int = Field(ge=1, le=12)
    year: int
    categories: list[CategoryAnalyticsItem]


class FinancialSummaryResponse(BaseModel):
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
