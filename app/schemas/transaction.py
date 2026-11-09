from pydantic import BaseModel, Field,ConfigDict,model_validator
from decimal import Decimal
from datetime import datetime
from typing import Literal
import uuid

class TransactionCreate(BaseModel):
    amount: Decimal =Field(gt=0,max_digits=12,decimal_places=2)
    transaction_type: Literal["income", "expense"]
    category: str =Field(min_length=1,max_length=100)
    description: str | None = Field(default=None,max_length=1000)
    transaction_date: datetime
    merchant: str | None =Field(default=None,max_length=255)
    
class TransactionResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    amount: Decimal
    transaction_type: Literal["income", "expense"]
    category: str
    description: str | None
    transaction_date: datetime
    merchant: str | None
    source: str
    external_reference: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
class TransactionUpdate(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    transaction_type: Literal["income", "expense"] | None = None
    category: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    transaction_date: datetime | None = None
    merchant: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        required_fields = [
            "amount",
            "transaction_type",
            "category",
            "transaction_date"
        ]

        for field in required_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self
    
class TransactionListResponse(BaseModel):
    total: int
    page: int
    limit: int
    total_pages: int
    transactions: list[TransactionResponse]