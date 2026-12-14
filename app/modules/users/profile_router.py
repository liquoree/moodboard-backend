from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.cards.pagination import InvalidCursorError, decode_cursor
from app.modules.cards.schemas import CardPage
from app.modules.cards.service import list_cards_page
from app.modules.collections.schemas import CollectionPage
from app.modules.collections.service import list_collections
from app.modules.images.processor import MAX_UPLOAD_BYTES, ImageValidationError
from app.modules.users.avatar import replace_avatar
from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User
from app.modules.users.profile_schemas import ProfileMe, ProfilePublic, ProfileUpdate
from app.modules.users.profile_service import get_my_profile, get_profile, update_profile
from app.modules.users.repository import get_by_username

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=ProfileMe)
async def my_profile(session: SessionDep, user: CurrentUserDep) -> ProfileMe:
    return await get_my_profile(session, user)


@router.patch("/me", response_model=ProfileMe)
async def edit_profile(data: ProfileUpdate, session: SessionDep, user: CurrentUserDep) -> ProfileMe:
    if "username" in data.model_fields_set and data.username is None:
        raise HTTPException(status_code=422, detail={"code": "invalid_username"})
    try:
        await update_profile(session, user, data)
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail={"code": "user_already_exists", "field": exc.field}) from exc
    return await get_my_profile(session, user)


@router.put("/me/avatar", response_model=ProfileMe)
async def upload_avatar(
    session: SessionDep,
    user: CurrentUserDep,
    image: Annotated[UploadFile, File(description="JPEG, PNG or WebP, up to 12 MiB")],
) -> ProfileMe:
    try:
        content = await image.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await image.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail={"code": "image_too_large"})
    try:
        await replace_avatar(session, user, content)
    except ImageValidationError as exc:
        code = 413 if exc.code in {"image_too_large", "image_too_many_pixels"} else 422
        if exc.code == "unsupported_image_format":
            code = 415
        raise HTTPException(status_code=code, detail={"code": exc.code}) from exc
    return await get_my_profile(session, user)


async def _find_user(session: SessionDep, username: str) -> User:
    user = await get_by_username(session, username.lower())
    if user is None:
        raise HTTPException(status_code=404, detail={"code": "user_not_found"})
    return user


@router.get("/{username}", response_model=ProfilePublic)
async def public_profile(username: str, session: SessionDep) -> ProfilePublic:
    user = await _find_user(session, username)
    return await get_profile(session, user)


@router.get("/{username}/cards", response_model=CardPage)
async def public_user_cards(
    username: str,
    session: SessionDep,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CardPage:
    user = await _find_user(session, username)
    before: tuple[datetime, UUID] | None = None
    if cursor is not None:
        try:
            before = decode_cursor(cursor)
        except InvalidCursorError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_cursor"}) from exc
    return await list_cards_page(session, limit=limit, before=before, q=None, tag=None, author_id=user.id)


@router.get("/{username}/collections", response_model=CollectionPage)
async def public_user_collections(
    username: str,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CollectionPage:
    user = await _find_user(session, username)
    return await list_collections(session, owner_id=user.id, include_private=False, limit=limit, offset=offset)
