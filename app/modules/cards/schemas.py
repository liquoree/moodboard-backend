from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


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
