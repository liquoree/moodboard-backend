from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Index
from sqlmodel import Field, SQLModel


class Card(SQLModel, table=True):
    __tablename__ = "cards"
    __table_args__ = (
        Index("ix_cards_created_id", "created_at", "id"),
        Index("ix_cards_author_created_id", "author_id", "created_at", "id"),
        CheckConstraint("length(trim(title)) > 0", name="ck_cards_title_not_blank"),
        CheckConstraint("width > 0", name="ck_cards_width_positive"),
        CheckConstraint("height > 0", name="ck_cards_height_positive"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    author_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE", nullable=False, index=True)
    title: str = Field(max_length=120, nullable=False)
    description: str | None = Field(default=None, max_length=2000)
    image_key: str = Field(nullable=False)
    preview_key: str = Field(nullable=False)
    width: int = Field(gt=0, nullable=False)
    height: int = Field(gt=0, nullable=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=False)
