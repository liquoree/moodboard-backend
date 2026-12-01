from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User

_UNIQUE_FIELDS = {
    "uq_users_email": "email",
    "uq_users_username": "username",
}


def unique_violation_field(exc: IntegrityError) -> str | None:
    if getattr(exc.orig, "sqlstate", None) != "23505":
        return None

    for error in (exc.orig, getattr(exc.orig, "__cause__", None)):
        name = getattr(error, "constraint_name", None)
        if isinstance(name, str) and name in _UNIQUE_FIELDS:
            return _UNIQUE_FIELDS[name]
    return None


async def get_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def get_by_username(session: AsyncSession, username: str) -> User | None:
    statement = select(User).where(User.username == username)
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def create_user(session: AsyncSession, user: User) -> User:
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        if field := unique_violation_field(exc):
            raise UserAlreadyExistsError(field) from exc
        raise
    return user
