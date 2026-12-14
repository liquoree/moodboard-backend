from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.modules.cards.model import Card
from app.modules.cards.sorting import CardSort
from app.modules.likes.model import Like
from app.modules.tags.model import CardTag, Tag
from app.modules.users.model import User


async def get_card_with_author(session: AsyncSession, card_id: UUID) -> tuple[Card, User] | None:
    statement = select(Card, User).join(User, col(Card.author_id) == col(User.id)).where(col(Card.id) == card_id)
    row = (await session.execute(statement)).one_or_none()
    return (row[0], row[1]) if row is not None else None


async def list_card_rows(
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
) -> list[tuple[Card, User]]:
    statement = select(Card, User).join(User, col(Card.author_id) == col(User.id))
    if author_id is not None:
        statement = statement.where(col(Card.author_id) == author_id)
    if liked_by is not None:
        liked_card_ids = select(Like.card_id).where(col(Like.user_id) == liked_by)
        statement = statement.where(col(Card.id).in_(liked_card_ids))
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(col(Card.title).ilike(pattern, escape="\\"), col(Card.description).ilike(pattern, escape="\\"))
        )
    if tag is not None:
        card_ids = select(CardTag.card_id).join(Tag, col(Tag.id) == col(CardTag.tag_id)).where(col(Tag.name) == tag)
        statement = statement.where(col(Card.id).in_(card_ids))
    if sort == "popular":
        likes_by_card = (
            select(col(Like.card_id).label("card_id"), func.count().label("likes_count"))
            .group_by(col(Like.card_id))
            .subquery()
        )
        likes_count = func.coalesce(likes_by_card.c.likes_count, 0)
        statement = statement.outerjoin(likes_by_card, col(Card.id) == likes_by_card.c.card_id)
        if popular_before is not None:
            count, stamp, card_id = popular_before
            statement = statement.where(
                or_(
                    likes_count < count,
                    and_(likes_count == count, col(Card.created_at) < stamp),
                    and_(likes_count == count, col(Card.created_at) == stamp, col(Card.id) < card_id),
                )
            )
        statement = statement.order_by(likes_count.desc(), col(Card.created_at).desc(), col(Card.id).desc())
    elif sort == "oldest":
        if before is not None:
            stamp, card_id = before
            statement = statement.where(
                or_(col(Card.created_at) > stamp, and_(col(Card.created_at) == stamp, col(Card.id) > card_id))
            )
        statement = statement.order_by(col(Card.created_at).asc(), col(Card.id).asc())
    else:
        if before is not None:
            stamp, card_id = before
            statement = statement.where(
                or_(col(Card.created_at) < stamp, and_(col(Card.created_at) == stamp, col(Card.id) < card_id))
            )
        statement = statement.order_by(col(Card.created_at).desc(), col(Card.id).desc())

    statement = statement.limit(limit + 1)
    result = await session.execute(statement)
    return [(card, author) for card, author in result.all()]


async def get_card_metadata(
    session: AsyncSession, card_ids: list[UUID]
) -> tuple[dict[UUID, list[str]], dict[UUID, int]]:
    if not card_ids:
        return {}, {}
    tags: dict[UUID, list[str]] = {}
    statement = (
        select(CardTag.card_id, Tag.name)
        .join(Tag, col(Tag.id) == col(CardTag.tag_id))
        .where(col(CardTag.card_id).in_(card_ids))
        .order_by(col(Tag.name))
    )
    result = await session.execute(statement)
    for card_id, tag in result.all():
        tags.setdefault(card_id, []).append(tag)

    counts_result = await session.execute(
        select(Like.card_id, func.count()).where(col(Like.card_id).in_(card_ids)).group_by(col(Like.card_id))
    )
    counts = {card_id: int(total) for card_id, total in counts_result.all()}
    return tags, counts


async def count_card_likes(session: AsyncSession, card_id: UUID) -> int:
    result = await session.execute(select(func.count()).select_from(Like).where(col(Like.card_id) == card_id))
    return int(result.scalar_one())
