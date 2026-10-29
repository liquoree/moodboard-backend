from uuid import UUID, uuid4
from sqlalchemy import UniqueConstraint, CheckConstraint
from sqlmodel import Field, SQLModel
from pydantic import BaseModel, EmailStr
from datetime import datetime, timezone

class User(SQLModel, table=True):
    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),
        CheckConstraint("username = lower(username)", name="ck_users_username_lowercase"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(max_length=254, nullable=False)
    username: str = Field(nullable=False, max_length=30)
    hashed_password: str = Field(nullable=False, max_length=254)
    avatar_image_key: str = Field(nullable=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))