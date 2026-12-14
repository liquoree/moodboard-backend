from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.cards.model import Card
from app.modules.cards.repository import get_card_with_author
from app.modules.cards.schemas import CardPublic
from app.modules.cards.service import create_card
from app.modules.files.storage import get_file_url
from app.modules.images.processor import MAX_UPLOAD_BYTES, Crop, ImageValidationError
from app.modules.users.model import User

router = APIRouter(prefix="/cards", tags=["cards"])


def _to_public(card: Card, author: User) -> CardPublic:
    return CardPublic(
        id=card.id, author_id=author.id, author_username=author.username,
        title=card.title, description=card.description,
        image_url=get_file_url(card.image_key), preview_url=get_file_url(card.preview_key),
        width=card.width, height=card.height, created_at=card.created_at,
    )


@router.post("", response_model=CardPublic, status_code=status.HTTP_201_CREATED)
async def upload_card(
    session: SessionDep,
    user: CurrentUserDep,
    image: Annotated[UploadFile, File(description="JPEG, PNG or WebP, up to 12 MiB")],
    title: Annotated[str, Form(min_length=1, max_length=120)],
    description: Annotated[str | None, Form(max_length=2000)] = None,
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
        content = await image.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await image.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail={"code": "image_too_large"})

    try:
        card = await create_card(session, user, title.strip(), description, content, crop)
    except ImageValidationError as exc:
        status_code = 413 if exc.code in {"image_too_large", "image_too_many_pixels"} else 422
        if exc.code == "unsupported_image_format":
            status_code = 415
        raise HTTPException(status_code=status_code, detail={"code": exc.code}) from exc
    return _to_public(card, user)


@router.get("/{card_id}", response_model=CardPublic)
async def get_card(card_id: UUID, session: SessionDep) -> CardPublic:
    item = await get_card_with_author(session, card_id)
    if item is None:
        raise HTTPException(status_code=404, detail={"code": "card_not_found"})
    card, author = item
    return _to_public(card, author)
