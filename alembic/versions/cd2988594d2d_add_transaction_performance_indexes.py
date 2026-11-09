"""add transaction performance indexes

Revision ID: cd2988594d2d
Revises: c2cee4b548c1
Create Date: 2026-11-09 20:40:24.305039

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cd2988594d2d'
down_revision: Union[str, Sequence[str], None] = 'c2cee4b548c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "ix_transactions_user_date",
        "transactions",
        ["user_id", "transaction_date"],
        unique=False
    )
    
    op.create_index(
        "ix_transactions_user_category",
        "transactions",
        ["user_id", "category"],
        unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_transactions_user_category",
        table_name="transactions"
    )
    
    op.drop_index(
        "ix_transactions_user_date",
        table_name="transactions"
    )
