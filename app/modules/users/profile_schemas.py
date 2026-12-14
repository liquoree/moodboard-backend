from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserStats(BaseModel):
    cards_count: int
    likes_received: int
    public_collections_count: int


class ProfilePublic(BaseModel):
    id: UUID
    username: str
    avatar_url: str
    bio: str | None
    created_at: datetime
    stats: UserStats


class ProfileMe(ProfilePublic):
    email: EmailStr


class ProfileUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    bio: str | None = Field(default=None, max_length=500)

    @field_validator("bio")
    @classmethod
    def clean_bio(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None
