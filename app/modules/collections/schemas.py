from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.modules.cards.schemas import CardPublic


class CollectionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    is_public: bool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("title cannot be blank")
        return title


class CollectionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    is_public: bool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        title = value.strip()
        if not title:
            raise ValueError("title cannot be blank")
        return title


class CollectionPublic(BaseModel):
    id: UUID
    owner_id: UUID
    owner_username: str
    title: str
    is_public: bool
    cover_url: str | None
    cards_count: int
    created_at: datetime


class CollectionPage(BaseModel):
    items: list[CollectionPublic]
    total: int
    limit: int
    offset: int


class CollectionCardsPage(BaseModel):
    items: list[CardPublic]
    total: int
    limit: int
    offset: int
