"""reading status, history and optimistic lock

Revision ID: a3c9d1e7b2f4
Revises: f8ffc6e2596e
Create Date: 2026-12-24 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a3c9d1e7b2f4'
down_revision: Union[str, None] = 'f8ffc6e2596e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATUSES = ('want', 'reading', 'read', 'abandoned')


def upgrade() -> None:
    reading_status = sa.Enum(*STATUSES, name='readingstatus')
    reading_status.create(op.get_bind(), checkfirst=True)
    # Колонки ниже используют уже созданный тип, повторно не создаём.
    status_type = postgresql.ENUM(
        *STATUSES, name='readingstatus', create_type=False
    )

    op.add_column(
        'favorite',
        sa.Column(
            'status', status_type, nullable=False, server_default='want'
        ),
    )
    op.add_column(
        'favorite',
        sa.Column(
            'version_id', sa.Integer(), nullable=False, server_default='1'
        ),
    )
    # Старые отметки «прочитано» переносим в новый статус.
    op.execute("UPDATE favorite SET status = 'read' WHERE is_read")

    op.add_column(
        'book',
        sa.Column(
            'read_count', sa.Integer(), nullable=False, server_default='0'
        ),
    )

    op.create_table(
        'reading_history',
        sa.Column('favorite_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('book_id', sa.Integer(), nullable=False),
        sa.Column('from_status', status_type, nullable=False),
        sa.Column('to_status', status_type, nullable=False),
        sa.Column(
            'changed_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ['favorite_id'], ['favorite.id'], ondelete='CASCADE'
        ),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['book_id'], ['book.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_reading_history_favorite_id', 'reading_history', ['favorite_id']
    )


def downgrade() -> None:
    op.drop_index('ix_reading_history_favorite_id', table_name='reading_history')
    op.drop_table('reading_history')
    op.drop_column('book', 'read_count')
    op.drop_column('favorite', 'version_id')
    op.drop_column('favorite', 'status')
    sa.Enum(name='readingstatus').drop(op.get_bind(), checkfirst=True)
