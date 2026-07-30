"""add_github_token

Revision ID: edb687adfa24
Revises: 674e55594d66
Create Date: 2026-07-08 15:12:55.553813

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


                                        
revision: str = 'edb687adfa24'
down_revision: Union[str, None] = '674e55594d66'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
                                                                 
    op.add_column('users', sa.Column('github_access_token', sa.String(length=255), nullable=True))
                                  


def downgrade() -> None:
                                                                 
    op.drop_column('users', 'github_access_token')
                                  
