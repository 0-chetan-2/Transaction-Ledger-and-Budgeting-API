"""add database integrity constraints

Revision ID: c23f25f50b66
Revises: cd2988594d2d
Create Date: 2026-12-21 19:11:37.655053

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c23f25f50b66'
down_revision: Union[str, Sequence[str], None] = 'cd2988594d2d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        "ck_transactions_amount_positive",
        "transactions",
        "amount > 0",
    )
    op.create_check_constraint(
        "ck_transactions_valid_type",
        "transactions",
        "transaction_type IN ('income', 'expense')",
    )
    op.create_check_constraint(
        "ck_budgets_amount_positive",
        "budgets",
        "amount > 0",
    )
    op.create_check_constraint(
        "ck_budgets_valid_month",
        "budgets",
        "month BETWEEN 1 AND 12",
    )
    op.create_check_constraint(
        "ck_budgets_valid_year",
        "budgets",
        "year BETWEEN 2000 AND 2100",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_budgets_valid_year",
        "budgets",
        type_="check",
    )
    op.drop_constraint(
        "ck_budgets_valid_month",
        "budgets",
        type_="check",
    )
    op.drop_constraint(
        "ck_budgets_amount_positive",
        "budgets",
        type_="check",
    )
    op.drop_constraint(
        "ck_transactions_valid_type",
        "transactions",
        type_="check",
    )
    op.drop_constraint(
        "ck_transactions_amount_positive",
        "transactions",
        type_="check",
    )
