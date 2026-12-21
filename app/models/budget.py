import uuid
from app.db.base import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.user import User
from sqlalchemy.orm import Mapped,mapped_column,relationship
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from datetime import datetime
from decimal import Decimal

class Budget(Base):
    
    __tablename__='budgets'
    
    id: Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] =mapped_column(ForeignKey('users.id'),nullable=False)
    category: Mapped[str]=mapped_column(String(100),nullable=False)
    amount: Mapped[Decimal]=mapped_column(Numeric(precision=12,scale=2),nullable=False)
    month:Mapped[int]=mapped_column(Integer,nullable=False)
    year:Mapped[int]=mapped_column(Integer,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
    
    user:Mapped["User"]=relationship(back_populates="budgets")
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "category",
            "month",
            "year",
            name="uq_user_category_month_year"
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_budgets_amount_positive",
        ),
        CheckConstraint(
            "month BETWEEN 1 AND 12",
            name="ck_budgets_valid_month",
        ),
        CheckConstraint(
            "year BETWEEN 2000 AND 2100",
            name="ck_budgets_valid_year",
        ),
    )