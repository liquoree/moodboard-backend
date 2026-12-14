"""add cards, tags, likes and collections

Revision ID: d304c947e2b1
Revises: bed2974237ac
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "d304c947e2b1"
down_revision: str | None = "bed2974237ac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=True),
        sa.Column("image_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("preview_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.CheckConstraint("length(trim(title)) > 0", name="ck_cards_title_not_blank"),
        sa.CheckConstraint("width > 0", name="ck_cards_width_positive"),
        sa.CheckConstraint("height > 0", name="ck_cards_height_positive"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cards_author_id", "cards", ["author_id"])
    op.create_index("ix_cards_created_id", "cards", ["created_at", "id"])

    op.create_table(
        "tags",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.CheckConstraint("name = lower(name)", name="ck_tags_name_lowercase"),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_tags_name_not_blank"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_tags_name"),
    )

    op.create_table(
        "collections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.CheckConstraint("length(trim(title)) > 0", name="ck_collections_title_not_blank"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_collections_owner_id", "collections", ["owner_id"])

    op.create_table(
        "card_tags",
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["tags.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("card_id", "tag_id"),
    )
    op.create_index("ix_card_tags_tag_id", "card_tags", ["tag_id"])

    op.create_table(
        "collection_cards",
        sa.Column("collection_id", sa.Uuid(), nullable=False),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("added_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("collection_id", "card_id"),
    )
    op.create_index("ix_collection_cards_card_id", "collection_cards", ["card_id"])
    op.create_index("ix_collection_cards_added", "collection_cards", ["collection_id", "added_at"])

    op.create_table(
        "likes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "card_id"),
    )
    op.create_index("ix_likes_card_id", "likes", ["card_id"])


def downgrade() -> None:
    op.drop_index("ix_likes_card_id", table_name="likes")
    op.drop_table("likes")
    op.drop_index("ix_collection_cards_added", table_name="collection_cards")
    op.drop_index("ix_collection_cards_card_id", table_name="collection_cards")
    op.drop_table("collection_cards")
    op.drop_index("ix_card_tags_tag_id", table_name="card_tags")
    op.drop_table("card_tags")
    op.drop_index("ix_collections_owner_id", table_name="collections")
    op.drop_table("collections")
    op.drop_table("tags")
    op.drop_index("ix_cards_created_id", table_name="cards")
    op.drop_index("ix_cards_author_id", table_name="cards")
    op.drop_table("cards")
