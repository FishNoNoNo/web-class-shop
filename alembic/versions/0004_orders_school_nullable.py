"""orders.school nullable

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite 不支持直接 ALTER COLUMN，batch 模式会重建表
    with op.batch_alter_table('orders') as batch_op:
        batch_op.alter_column('school', existing_type=sa.String(length=100), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE orders SET school = '' WHERE school IS NULL")
    with op.batch_alter_table('orders') as batch_op:
        batch_op.alter_column('school', existing_type=sa.String(length=100), nullable=False)
