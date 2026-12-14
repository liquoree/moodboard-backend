from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Index
from sqlmodel import Field, SQLModel


class Collection(SQLModel, table=True):
    __tablename__ = "collections"
    __table_args__ = (CheckConstraint("length(trim(title)) > 0", name="ck_collections_title_not_blank"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    owner_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE", nullable=False, index=True)
    title: str = Field(max_length=120, nullable=False)
    is_public: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=False)


class CollectionCard(SQLModel, table=True):
    __tablename__ = "collection_cards"
    __table_args__ = (Index("ix_collection_cards_added", "collection_id", "added_at"),)

    collection_id: UUID = Field(foreign_key="collections.id", ondelete="CASCADE", primary_key=True)
    card_id: UUID = Field(foreign_key="cards.id", ondelete="CASCADE", primary_key=True, index=True)
    added_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=False)
