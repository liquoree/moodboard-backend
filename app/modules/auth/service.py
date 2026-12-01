import asyncio
import logging
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.security import hash_password, verify_password
from app.modules.avatars.generator import generate_avatar
from app.modules.files.storage import delete_file, save_file
from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User
from app.modules.users.repository import (
    create_user,
    get_by_email,
    get_by_username,
    unique_violation_field,
)
from app.modules.users.schemas import UserCreate, UserLogin

logger = logging.getLogger(__name__)
_dummy_password_hash = hash_password("dummy-password-for-nonexistent-account")


async def _cleanup_avatar(key: str) -> None:
    try:
        await asyncio.to_thread(delete_file, key)
    except Exception:
        logger.exception("Avatar cleanup failed: %s", key)


async def _rollback_safely(session: AsyncSession) -> None:
    try:
        await session.rollback()
    except Exception:
        logger.exception("Rollback failed")


async def register_user(session: AsyncSession, data: UserCreate) -> User:
    email = str(data.email).lower()
    username = data.username.lower()

    if await get_by_email(session, email) is not None:
        raise UserAlreadyExistsError("email")
    if await get_by_username(session, username) is not None:
        raise UserAlreadyExistsError("username")

    user_id = uuid4()
    hashed_password = await asyncio.to_thread(hash_password, data.password)
    avatar_key = f"avatars/{user_id}.png"
    avatar_bytes = await asyncio.to_thread(generate_avatar)

    user = User(
        id=user_id,
        email=email,
        username=username,
        hashed_password=hashed_password,
        avatar_image_key=avatar_key,
    )

    avatar_saved = False
    try:
        await asyncio.to_thread(save_file, avatar_key, avatar_bytes)
        avatar_saved = True
        await create_user(session, user)
    except Exception:
        await _rollback_safely(session)
        if avatar_saved:
            await _cleanup_avatar(avatar_key)
        raise

    try:
        await session.commit()
    except IntegrityError as exc:
        await _rollback_safely(session)
        await _cleanup_avatar(avatar_key)
        if field := unique_violation_field(exc):
            raise UserAlreadyExistsError(field) from exc
        raise
    except Exception:
        logger.exception("Commit outcome is unknown for user %s; avatar retained", user_id)
        await _rollback_safely(session)
        raise

    return user


async def authenticate_user(session: AsyncSession, data: UserLogin) -> User | None:
    login = data.login.strip().lower()
    if not login:
        return None

    if "@" in login:
        user = await get_by_email(session, login)
    else:
        user = await get_by_username(session, login)

    expected_hash = user.hashed_password if user is not None else _dummy_password_hash
    valid_password = await asyncio.to_thread(verify_password, data.password, expected_hash)
    return user if user is not None and valid_password else None
