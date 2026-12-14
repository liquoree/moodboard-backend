from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


class Tag(SQLModel, table=True):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("name", name="uq_tags_name"),
        CheckConstraint("name = lower(name)", name="ck_tags_name_lowercase"),
        CheckConstraint("length(trim(name)) > 0", name="ck_tags_name_not_blank"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(max_length=50, nullable=False)


class CardTag(SQLModel, table=True):
    __tablename__ = "card_tags"

    card_id: UUID = Field(foreign_key="cards.id", ondelete="CASCADE", primary_key=True)
    tag_id: UUID = Field(foreign_key="tags.id", ondelete="CASCADE", primary_key=True, index=True)
