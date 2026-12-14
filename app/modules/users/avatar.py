import asyncio
import logging
from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.storage import delete_file, save_file
from app.modules.images.processor import process_image
from app.modules.users.model import User

logger = logging.getLogger(__name__)
AVATAR_SIZE = 256


def prepare_avatar(content: bytes) -> bytes:
    processed = process_image(content)
    with Image.open(BytesIO(processed.original)) as image:
        cropped = ImageOps.fit(image, (AVATAR_SIZE, AVATAR_SIZE), method=Image.Resampling.LANCZOS)
        buffer = BytesIO()
        cropped.save(buffer, format="WEBP", quality=85, method=5)
        return buffer.getvalue()


async def replace_avatar(session: AsyncSession, user: User, content: bytes) -> None:
    avatar = await asyncio.to_thread(prepare_avatar, content)
    key = f"avatars/{user.id}/{uuid4()}.webp"
    await asyncio.to_thread(save_file, key, avatar)
    old_key = user.avatar_image_key
    user.avatar_image_key = key
    try:
        await session.commit()
    except Exception:
        logger.exception("Avatar commit failed; new file retained because commit outcome may be unknown")
        await session.rollback()
        raise
    try:
        await asyncio.to_thread(delete_file, old_key)
    except OSError:
        logger.warning("Old avatar cleanup failed: %s", old_key)
