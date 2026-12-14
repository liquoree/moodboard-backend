from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.cards.model import Card
from app.modules.collections.auth import OptionalUserDep
from app.modules.collections.model import Collection, CollectionCard
from app.modules.collections.schemas import (
    CollectionCardsPage,
    CollectionCreate,
    CollectionPage,
    CollectionPublic,
    CollectionUpdate,
)
from app.modules.collections.service import (
    collection_to_public,
    find_collection,
    list_collection_cards,
    list_collections,
)
from app.modules.users.model import User

router = APIRouter(prefix="/collections", tags=["collections"])


async def _visible_collection(session: SessionDep, collection_id: UUID, viewer: User | None) -> tuple[Collection, User]:
    item = await find_collection(session, collection_id)
    if item is None:
        raise HTTPException(status_code=404, detail={"code": "collection_not_found"})
    collection, owner = item
    if not collection.is_public and (viewer is None or viewer.id != collection.owner_id):
        raise HTTPException(status_code=404, detail={"code": "collection_not_found"})
    return collection, owner


async def _owned_collection(session: SessionDep, collection_id: UUID, user: User) -> Collection:
    collection = await session.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail={"code": "collection_not_found"})
    if collection.owner_id != user.id:
        raise HTTPException(status_code=403, detail={"code": "not_collection_owner"})
    return collection


@router.post("", response_model=CollectionPublic, status_code=status.HTTP_201_CREATED)
async def create_collection(data: CollectionCreate, session: SessionDep, user: CurrentUserDep) -> CollectionPublic:
    collection = Collection(owner_id=user.id, title=data.title, is_public=data.is_public)
    session.add(collection)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return await collection_to_public(session, collection, user)


@router.get("", response_model=CollectionPage)
async def public_collections(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CollectionPage:
    return await list_collections(session, owner_id=None, include_private=False, limit=limit, offset=offset)


@router.get("/mine", response_model=CollectionPage)
async def my_collections(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CollectionPage:
    return await list_collections(session, owner_id=user.id, include_private=True, limit=limit, offset=offset)


@router.get("/{collection_id}", response_model=CollectionPublic)
async def get_collection(collection_id: UUID, session: SessionDep, viewer: OptionalUserDep) -> CollectionPublic:
    collection, owner = await _visible_collection(session, collection_id, viewer)
    return await collection_to_public(session, collection, owner)


@router.get("/{collection_id}/cards", response_model=CollectionCardsPage)
async def get_collection_cards(
    collection_id: UUID,
    session: SessionDep,
    viewer: OptionalUserDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CollectionCardsPage:
    collection, _ = await _visible_collection(session, collection_id, viewer)
    return await list_collection_cards(session, collection.id, limit=limit, offset=offset)


@router.patch("/{collection_id}", response_model=CollectionPublic)
async def update_collection(
    collection_id: UUID, data: CollectionUpdate, session: SessionDep, user: CurrentUserDep
) -> CollectionPublic:
    collection = await _owned_collection(session, collection_id, user)
    if "title" in data.model_fields_set:
        if data.title is None:
            raise HTTPException(status_code=422, detail={"code": "invalid_title"})
        collection.title = data.title
    if "is_public" in data.model_fields_set:
        if data.is_public is None:
            raise HTTPException(status_code=422, detail={"code": "invalid_is_public"})
        collection.is_public = data.is_public
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return await collection_to_public(session, collection, user)


@router.delete("/{collection_id}", status_code=204)
async def delete_collection(collection_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    collection = await _owned_collection(session, collection_id, user)
    try:
        await session.delete(collection)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return Response(status_code=204)


@router.put("/{collection_id}/cards/{card_id}", response_model=CollectionPublic)
async def add_collection_card(
    collection_id: UUID, card_id: UUID, session: SessionDep, user: CurrentUserDep
) -> CollectionPublic:
    collection = await _owned_collection(session, collection_id, user)
    if await session.get(Card, card_id) is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})
    try:
        await session.execute(
            insert(CollectionCard).values(
                collection_id=collection_id,
                card_id=card_id,
                added_at=datetime.now(timezone.utc),
            ).on_conflict_do_nothing()
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return await collection_to_public(session, collection, user)


@router.delete("/{collection_id}/cards/{card_id}", status_code=204)
async def remove_collection_card(
    collection_id: UUID, card_id: UUID, session: SessionDep, user: CurrentUserDep
) -> Response:
    await _owned_collection(session, collection_id, user)
    try:
        await session.execute(delete(CollectionCard).where(
            col(CollectionCard.collection_id) == collection_id,
            col(CollectionCard.card_id) == card_id,
        ))
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return Response(status_code=204)
