from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User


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
        if getattr(exc.orig, "sqlstate", None) == "23505":
            original_error = exc.orig.__cause__
            constraint_name = getattr(original_error, "constraint_name", None)

            fields = {
                "uq_users_email": "email",
                "uq_users_username": "username",
            }

            if isinstance(constraint_name, str):
                if field := fields.get(constraint_name):
                    raise UserAlreadyExistsError(field) from exc

        raise

    return user