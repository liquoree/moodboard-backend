"""add composite index for author card feeds

Revision ID: e751c826a149
Revises: d304c947e2b1
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e751c826a149"
down_revision: str | None = "d304c947e2b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_cards_author_created_id", "cards", ["author_id", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_cards_author_created_id", table_name="cards")
