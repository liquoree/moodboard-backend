from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.cards.pagination import InvalidCursorError, decode_cursor
from app.modules.cards.repository import get_card_with_author
from app.modules.cards.schemas import CardPage, CardPublic, CardUpdate
from app.modules.cards.service import card_to_public, create_card, delete_card, list_cards_page, update_card
from app.modules.cards.sorting import CardSort, decode_popular_cursor
from app.modules.images.processor import MAX_UPLOAD_BYTES, Crop, ImageValidationError
from app.modules.tags.service import InvalidTagError, normalize_tag, normalize_tags

router = APIRouter(prefix="/cards", tags=["cards"])


def _get_before(value: str | None) -> tuple[datetime, UUID] | None:
    if value is None:
        return None
    try:
        return decode_cursor(value)
    except InvalidCursorError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_cursor"}) from exc


def _get_tag(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return normalize_tag(value)
    except InvalidTagError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_tag"}) from exc


@router.post("", response_model=CardPublic, status_code=status.HTTP_201_CREATED)
async def upload_card(
    session: SessionDep,
    user: CurrentUserDep,
    image: Annotated[UploadFile, File(description="JPEG, PNG or WebP, up to 12 MiB")],
    title: Annotated[str, Form(min_length=1, max_length=120)],
    description: Annotated[str | None, Form(max_length=2000)] = None,
    tags: Annotated[str | None, Form(max_length=600, description="Comma-separated tags")] = None,
    crop_x: Annotated[int | None, Form(ge=0)] = None,
    crop_y: Annotated[int | None, Form(ge=0)] = None,
    crop_width: Annotated[int | None, Form(gt=0)] = None,
    crop_height: Annotated[int | None, Form(gt=0)] = None,
) -> CardPublic:
    values = (crop_x, crop_y, crop_width, crop_height)
    if any(value is None for value in values) and any(value is not None for value in values):
        raise HTTPException(status_code=422, detail={"code": "invalid_crop"})
    crop = None
    if all(value is not None for value in values):
        assert crop_x is not None and crop_y is not None and crop_width is not None and crop_height is not None
        crop = Crop(crop_x, crop_y, crop_width, crop_height)

    if not title.strip():
        raise HTTPException(status_code=422, detail={"code": "invalid_title"})
    try:
        names = normalize_tags(tags.split(",")) if tags else []
    except InvalidTagError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_tags"}) from exc

    try:
        content = await image.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await image.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail={"code": "image_too_large"})

    try:
        card = await create_card(session, user, title.strip(), description, content, crop, names)
    except ImageValidationError as exc:
        status_code = 413 if exc.code in {"image_too_large", "image_too_many_pixels"} else 422
        if exc.code == "unsupported_image_format":
            status_code = 415
        raise HTTPException(status_code=status_code, detail={"code": exc.code}) from exc
    return await card_to_public(session, card, user)


@router.get("", response_model=CardPage)
async def list_cards(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    tag: Annotated[str | None, Query(max_length=50)] = None,
    author_id: UUID | None = None,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    sort: CardSort = "newest",
) -> CardPage:
    before = _get_before(cursor) if sort != "popular" else None
    popular_before = None
    if sort == "popular" and cursor is not None:
        try:
            popular_before = decode_popular_cursor(cursor)
        except InvalidCursorError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_cursor"}) from exc
    return await list_cards_page(
        session, limit=limit, before=before, q=q.strip() if q else None,
        tag=_get_tag(tag), author_id=author_id, sort=sort, popular_before=popular_before,
    )


@router.get("/mine", response_model=CardPage)
async def my_cards(
    session: SessionDep,
    user: CurrentUserDep,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CardPage:
    return await list_cards_page(session, limit=limit, before=_get_before(cursor), q=None, tag=None, author_id=user.id)


@router.get("/liked", response_model=CardPage)
async def liked_cards(
    session: SessionDep,
    user: CurrentUserDep,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CardPage:
    return await list_cards_page(session, limit=limit, before=_get_before(cursor), q=None, tag=None,
                                 author_id=None, liked_by=user.id)


@router.get("/{card_id}", response_model=CardPublic)
async def get_card(card_id: UUID, session: SessionDep) -> CardPublic:
    item = await get_card_with_author(session, card_id)
    if item is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})
    card, author = item
    return await card_to_public(session, card, author)


@router.patch("/{card_id}", response_model=CardPublic)
async def patch_card(card_id: UUID, data: CardUpdate, session: SessionDep, user: CurrentUserDep) -> CardPublic:
    item = await get_card_with_author(session, card_id)
    if item is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})
    card, author = item
    if card.author_id != user.id:
        raise HTTPException(status_code=403, detail={"code": "not_card_owner"})
    if "title" in data.model_fields_set and data.title is None:
        raise HTTPException(status_code=422, detail={"code": "invalid_title"})
    if "tags" in data.model_fields_set and data.tags is None:
        raise HTTPException(status_code=422, detail={"code": "invalid_tags"})
    try:
        names = normalize_tags(data.tags) if data.tags is not None else None
    except InvalidTagError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_tags"}) from exc
    await update_card(session, card, data, names)
    return await card_to_public(session, card, author)


@router.delete("/{card_id}", status_code=204)
async def remove_card(card_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    item = await get_card_with_author(session, card_id)
    if item is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})
    card, _ = item
    if card.author_id != user.id:
        raise HTTPException(status_code=403, detail={"code": "not_card_owner"})
    await delete_card(session, card)
    return Response(status_code=204)
