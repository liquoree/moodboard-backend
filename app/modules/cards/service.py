import asyncio
import logging
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cards.model import Card
from app.modules.files.storage import delete_file, save_file
from app.modules.images.processor import Crop, process_image
from app.modules.users.model import User

logger = logging.getLogger(__name__)


async def _remove_files(keys: list[str]) -> None:
    for key in reversed(keys):
        try:
            await asyncio.to_thread(delete_file, key)
        except OSError:
            logger.exception("Cannot clean up image file: %s", key)


async def create_card(
    session: AsyncSession,
    author: User,
    title: str,
    description: str | None,
    image_content: bytes,
    crop: Crop | None = None,
) -> Card:
    processed = await asyncio.to_thread(process_image, image_content, crop)
    card_id = uuid4()
    original_key = f"cards/{card_id}/original.webp"
    preview_key = f"cards/{card_id}/preview.webp"
    card = Card(
        id=card_id, author_id=author.id, title=title, description=description,
        image_key=original_key, preview_key=preview_key,
        width=processed.width, height=processed.height,
    )
    saved: list[str] = []
    try:
        await asyncio.to_thread(save_file, original_key, processed.original)
        saved.append(original_key)
        await asyncio.to_thread(save_file, preview_key, processed.preview)
        saved.append(preview_key)
        session.add(card)
        await session.flush()
    except Exception:
        try:
            await session.rollback()
        except Exception:
            logger.exception("Rollback failed before card commit: %s", card_id)
        await _remove_files(saved)
        raise

    try:
        await session.commit()
    except Exception:
        logger.exception("Card commit failed; image files retained because commit outcome may be unknown: %s", card_id)
        try:
            await session.rollback()
        except Exception:
            logger.exception("Rollback failed after card commit error: %s", card_id)
        raise
    return card
