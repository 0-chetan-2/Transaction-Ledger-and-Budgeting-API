from app.db.base import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.budget import Budget
    from app.models.transaction import Transaction
from sqlalchemy.orm import Mapped,mapped_column,relationship
from sqlalchemy import String,func,DateTime
from datetime import datetime
import uuid

class User(Base):
    
    __tablename__='users'
    
    id: Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    username: Mapped[str] =mapped_column(String(100),nullable=False)
    email: Mapped[str]=mapped_column(String(255),nullable=False,unique=True)
    password_hash: Mapped[str]=mapped_column(String(255),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
    
    budgets:Mapped[list['Budget']]=relationship(back_populates='user')
    transactions:Mapped[list['Transaction']]=relationship(back_populates='user')