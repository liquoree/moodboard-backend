from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Field, SQLModel


class Like(SQLModel, table=True):
    __tablename__ = "likes"

    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE", primary_key=True)
    card_id: UUID = Field(foreign_key="cards.id", ondelete="CASCADE", primary_key=True, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), nullable=False)
