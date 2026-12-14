from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class CardPublic(BaseModel):
    id: UUID
    author_id: UUID
    author_username: str
    title: str
    description: str | None
    image_url: str
    preview_url: str
    width: int
    height: int
    created_at: datetime
    tags: list[str] = Field(default_factory=list)
    likes_count: int = 0


class CardPage(BaseModel):
    items: list[CardPublic]
    next_cursor: str | None


class CardUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None, max_length=10)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        result = value.strip()
        if not result:
            raise ValueError("title cannot be blank")
        return result
