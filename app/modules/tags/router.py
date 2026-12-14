from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import col, select

from app.modules.auth.dependencies import SessionDep
from app.modules.cards.pagination import InvalidCursorError, decode_cursor
from app.modules.cards.schemas import CardPage
from app.modules.cards.service import list_cards_page
from app.modules.tags.model import CardTag, Tag
from app.modules.tags.service import InvalidTagError, normalize_tag

router = APIRouter(prefix="/tags", tags=["tags"])


class TagPublic(BaseModel):
    name: str
    cards_count: int


@router.get("", response_model=list[TagPublic])
async def list_tags(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[TagPublic]:
    stmt = (
        select(Tag.name, func.count(col(CardTag.card_id)).label("cards_count"))
        .outerjoin(CardTag, col(CardTag.tag_id) == col(Tag.id))
        .group_by(col(Tag.id))
        .having(func.count(col(CardTag.card_id)) > 0)
    )
    if q:
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(col(Tag.name).ilike(f"%{escaped}%", escape="\\"))
    stmt = stmt.order_by(func.count(col(CardTag.card_id)).desc(), col(Tag.name)).limit(limit)
    result = await session.execute(stmt)
    return [TagPublic(name=name, cards_count=int(count)) for name, count in result.all()]


@router.get("/{name}/cards", response_model=CardPage)
async def cards_by_tag(
    name: str,
    session: SessionDep,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CardPage:
    try:
        tag = normalize_tag(name)
    except InvalidTagError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_tag"}) from exc
    before = None
    if cursor is not None:
        try:
            before = decode_cursor(cursor)
        except InvalidCursorError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_cursor"}) from exc
    return await list_cards_page(session, limit=limit, before=before, q=None, tag=tag, author_id=None)
