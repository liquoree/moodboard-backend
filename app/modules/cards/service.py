import asyncio
import logging
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cards.model import Card
from app.modules.cards.repository import get_card_metadata, list_card_rows
from app.modules.cards.schemas import CardPage, CardPublic, CardUpdate
from app.modules.cards.sorting import CardSort, encode_popular_cursor
from app.modules.files.storage import delete_file, get_file_url, save_file
from app.modules.images.processor import Crop, process_image
from app.modules.tags.service import replace_card_tags
from app.modules.users.model import User

logger = logging.getLogger(__name__)


async def _remove_files(keys: list[str]) -> None:
    for key in reversed(keys):
        try:
            await asyncio.to_thread(delete_file, key)
        except OSError:
            logger.exception("Cannot clean up image file: %s", key)


def to_public(card: Card, author: User, tags: list[str] | None = None, likes_count: int = 0) -> CardPublic:
    return CardPublic(
        id=card.id, author_id=author.id, author_username=author.username,
        title=card.title, description=card.description,
        image_url=get_file_url(card.image_key), preview_url=get_file_url(card.preview_key),
        width=card.width, height=card.height, created_at=card.created_at,
        tags=tags or [], likes_count=likes_count,
    )


async def card_to_public(session: AsyncSession, card: Card, author: User) -> CardPublic:
    tags, counts = await get_card_metadata(session, [card.id])
    return to_public(card, author, tags.get(card.id, []), counts.get(card.id, 0))


async def list_cards_page(
    session: AsyncSession,
    *,
    limit: int,
    before: tuple[datetime, UUID] | None,
    q: str | None,
    tag: str | None,
    author_id: UUID | None,
    liked_by: UUID | None = None,
    sort: CardSort = "newest",
    popular_before: tuple[int, datetime, UUID] | None = None,
) -> CardPage:
    from app.modules.cards.pagination import encode_cursor

    rows = await list_card_rows(
        session, limit=limit, before=before, q=q, tag=tag, author_id=author_id, liked_by=liked_by,
        sort=sort, popular_before=popular_before,
    )
    selected = rows[:limit]
    tags, counts = await get_card_metadata(session, [card.id for card, _ in selected])
    items = [to_public(card, author, tags.get(card.id, []), counts.get(card.id, 0)) for card, author in selected]
    next_cursor = None
    if len(rows) > limit:
        last_card = selected[-1][0]
        next_cursor = (
            encode_popular_cursor(last_card, counts.get(last_card.id, 0))
            if sort == "popular" else encode_cursor(last_card)
        )
    return CardPage(items=items, next_cursor=next_cursor)


async def create_card(
    session: AsyncSession,
    author: User,
    title: str,
    description: str | None,
    image_content: bytes,
    crop: Crop | None = None,
    tags: list[str] | None = None,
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
        if tags:
            await replace_card_tags(session, card.id, tags)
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


async def update_card(session: AsyncSession, card: Card, data: CardUpdate, tags: list[str] | None) -> None:
    if "title" in data.model_fields_set:
        assert data.title is not None
        card.title = data.title
    if "description" in data.model_fields_set:
        card.description = data.description
    try:
        if tags is not None:
            await replace_card_tags(session, card.id, tags)
        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def delete_card(session: AsyncSession, card: Card) -> None:
    await session.delete(card)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    await _remove_files([card.image_key, card.preview_key])
