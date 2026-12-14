from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.cards.model import Card
from app.modules.cards.repository import count_card_likes
from app.modules.likes.model import Like

router = APIRouter(prefix="/cards", tags=["likes"])


class LikeState(BaseModel):
    liked: bool
    likes_count: int


async def _ensure_card(session: SessionDep, card_id: UUID) -> None:
    if await session.get(Card, card_id) is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})


@router.put("/{card_id}/like", response_model=LikeState)
async def like_card(card_id: UUID, session: SessionDep, user: CurrentUserDep) -> LikeState:
    await _ensure_card(session, card_id)
    try:
        await session.execute(
            insert(Like).values(
                user_id=user.id, card_id=card_id, created_at=datetime.now(timezone.utc)
            ).on_conflict_do_nothing()
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return LikeState(liked=True, likes_count=await count_card_likes(session, card_id))


@router.delete("/{card_id}/like", response_model=LikeState)
async def unlike_card(card_id: UUID, session: SessionDep, user: CurrentUserDep) -> LikeState:
    await _ensure_card(session, card_id)
    try:
        await session.execute(delete(Like).where(col(Like.card_id) == card_id, col(Like.user_id) == user.id))
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return LikeState(liked=False, likes_count=await count_card_likes(session, card_id))


@router.get("/{card_id}/like", response_model=LikeState)
async def get_card_like(card_id: UUID, session: SessionDep, user: CurrentUserDep) -> LikeState:
    await _ensure_card(session, card_id)

    result = await session.execute(
        select(col(Like.user_id)).where(
            col(Like.card_id) == card_id,
            col(Like.user_id) == user.id,
        )
    )

    return LikeState(
        liked=result.first() is not None,
        likes_count=await count_card_likes(session, card_id),
    )
