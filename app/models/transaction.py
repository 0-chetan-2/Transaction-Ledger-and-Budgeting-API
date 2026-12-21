from app.db.base import Base
from sqlalchemy.orm import Mapped,mapped_column,relationship
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.user import User
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, func
from datetime import datetime
from decimal import Decimal
import uuid

class Transaction(Base):
    
    __tablename__='transactions'
    
    id: Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] =mapped_column(ForeignKey('users.id'),nullable=False)
    amount: Mapped[Decimal]=mapped_column(Numeric(precision=12,scale=2),nullable=False)
    transaction_type: Mapped[str]=mapped_column(String(20),nullable=False)
    category: Mapped[str]=mapped_column(String(100),nullable=False)
    description: Mapped[str | None]=mapped_column(Text,nullable=True)
    transaction_date: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False)
    merchant: Mapped[str | None]=mapped_column(String(255),nullable=True)
    source: Mapped[str]=mapped_column(String(50),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
    external_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )
    user:Mapped["User"]=relationship(back_populates="transactions")

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_transactions_amount_positive",
        ),
        CheckConstraint(
            "transaction_type IN ('income', 'expense')",
            name="ck_transactions_valid_type",
        ),
        Index("ix_transactions_user_date", "user_id", "transaction_date"),
        Index("ix_transactions_user_category", "user_id", "category"),
    )