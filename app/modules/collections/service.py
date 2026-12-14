from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.modules.cards.model import Card
from app.modules.cards.repository import get_card_metadata
from app.modules.cards.service import to_public
from app.modules.collections.model import Collection, CollectionCard
from app.modules.collections.schemas import CollectionCardsPage, CollectionPage, CollectionPublic
from app.modules.files.storage import get_file_url
from app.modules.users.model import User


async def find_collection(session: AsyncSession, collection_id: UUID) -> tuple[Collection, User] | None:
    statement = (
        select(Collection, User)
        .join(User, col(Collection.owner_id) == col(User.id))
        .where(col(Collection.id) == collection_id)
    )
    row = (await session.execute(statement)).one_or_none()
    return (row[0], row[1]) if row is not None else None


async def collection_metadata(
    session: AsyncSession, collection_ids: list[UUID]
) -> tuple[dict[UUID, int], dict[UUID, str]]:
    if not collection_ids:
        return {}, {}
    statement = (
        select(CollectionCard.collection_id, Card.preview_key)
        .join(Card, col(Card.id) == col(CollectionCard.card_id))
        .where(col(CollectionCard.collection_id).in_(collection_ids))
        .order_by(col(CollectionCard.added_at).desc(), col(CollectionCard.card_id).desc())
    )
    result = await session.execute(statement)
    counts: dict[UUID, int] = {}
    covers: dict[UUID, str] = {}
    for collection_id, preview_key in result.all():
        counts[collection_id] = counts.get(collection_id, 0) + 1
        if collection_id not in covers:
            covers[collection_id] = get_file_url(preview_key)
    return counts, covers


async def collection_to_public(session: AsyncSession, collection: Collection, owner: User) -> CollectionPublic:
    counts, covers = await collection_metadata(session, [collection.id])
    return CollectionPublic(
        id=collection.id,
        owner_id=owner.id,
        owner_username=owner.username,
        title=collection.title,
        is_public=collection.is_public,
        cover_url=covers.get(collection.id),
        cards_count=counts.get(collection.id, 0),
        created_at=collection.created_at,
    )


async def list_collections(
    session: AsyncSession, *, owner_id: UUID | None, include_private: bool, limit: int, offset: int
) -> CollectionPage:
    conditions = []
    if owner_id is not None:
        conditions.append(col(Collection.owner_id) == owner_id)
    if not include_private:
        conditions.append(col(Collection.is_public).is_(True))
    total = int((await session.execute(select(func.count()).select_from(Collection).where(*conditions))).scalar_one())
    statement = (
        select(Collection, User)
        .join(User, col(Collection.owner_id) == col(User.id))
        .where(*conditions)
        .order_by(col(Collection.created_at).desc(), col(Collection.id).desc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.execute(statement)).all()
    counts, covers = await collection_metadata(session, [collection.id for collection, _ in rows])
    items = [
        CollectionPublic(
            id=collection.id,
            owner_id=owner.id,
            owner_username=owner.username,
            title=collection.title,
            is_public=collection.is_public,
            cover_url=covers.get(collection.id),
            cards_count=counts.get(collection.id, 0),
            created_at=collection.created_at,
        )
        for collection, owner in rows
    ]
    return CollectionPage(items=items, total=total, limit=limit, offset=offset)


async def list_collection_cards(
    session: AsyncSession, collection_id: UUID, *, limit: int, offset: int
) -> CollectionCardsPage:
    total = int((await session.execute(
        select(func.count()).select_from(CollectionCard).where(col(CollectionCard.collection_id) == collection_id)
    )).scalar_one())
    statement = (
        select(Card, User)
        .join(CollectionCard, col(CollectionCard.card_id) == col(Card.id))
        .join(User, col(Card.author_id) == col(User.id))
        .where(col(CollectionCard.collection_id) == collection_id)
        .order_by(col(CollectionCard.added_at).desc(), col(CollectionCard.card_id).desc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.execute(statement)).all()
    tags, likes = await get_card_metadata(session, [card.id for card, _ in rows])
    return CollectionCardsPage(
        items=[to_public(card, author, tags.get(card.id, []), likes.get(card.id, 0)) for card, author in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
