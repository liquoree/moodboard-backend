from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from uuid import uuid4
import asyncio
import logging

from app.modules.auth.security import hash_password
from app.modules.avatars.generator import generate_avatar
from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User
from app.modules.users.schemas import UserCreate
from app.modules.files.storage import delete_file, save_file
from app.modules.users.repository import create_user, get_by_email, get_by_username

logger = logging.getLogger(__name__)


async def _cleanup_avatar(key: str) -> None:
    try:
        await asyncio.to_thread(delete_file, key)
    except Exception:
        logger.exception("Failed to delete avatar: %s", key)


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
        avatar_image_key=avatar_key
    )


    avatar_saved = False

    try:
        await asyncio.to_thread(save_file, avatar_key, avatar_bytes)
        avatar_saved = True
        await create_user(session, user)
    except Exception:
        await session.rollback()

        if avatar_saved:
            await _cleanup_avatar(avatar_key)

        raise

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()

        if avatar_saved:
            await _cleanup_avatar(avatar_key)

        raise

    except Exception:
        logger.exception("Commit failed for user %s; avatar retained", user_id)

        try:
            await session.rollback()
        except Exception:
            logger.exception("Rollback failed for user %s", user_id)

        raise

    return user
