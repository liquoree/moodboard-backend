from pydantic import BaseModel, Field, EmailStr
from uuid import UUID

class UserCreate(BaseModel):
    email: EmailStr = Field(max_length=254)
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)

class UserPublic(BaseModel):
    id: UUID
    username: str
    avatar_url: str

class UserLogin(BaseModel):
    login: str = Field(min_length=1, max_length=254)
    password: str = Field(max_length=128)