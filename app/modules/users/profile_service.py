from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.modules.cards.model import Card
from app.modules.collections.model import Collection
from app.modules.files.storage import get_file_url
from app.modules.likes.model import Like
from app.modules.user_profiles.model import UserProfile
from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User
from app.modules.users.profile_schemas import ProfileMe, ProfilePublic, ProfileUpdate, UserStats
from app.modules.users.repository import get_by_username, unique_violation_field


async def get_profile(session: AsyncSession, user: User) -> ProfilePublic:
    profile = await session.get(UserProfile, user.id)
    cards_count = int((await session.execute(
        select(func.count()).select_from(Card).where(col(Card.author_id) == user.id)
    )).scalar_one())
    likes_received = int((await session.execute(
        select(func.count()).select_from(Like)
        .join(Card, col(Like.card_id) == col(Card.id))
        .where(col(Card.author_id) == user.id)
    )).scalar_one())
    public_collections_count = int((await session.execute(
        select(func.count()).select_from(Collection)
        .where(col(Collection.owner_id) == user.id, col(Collection.is_public).is_(True))
    )).scalar_one())
    return ProfilePublic(
        id=user.id,
        username=user.username,
        avatar_url=get_file_url(user.avatar_image_key),
        bio=profile.bio if profile is not None else None,
        created_at=user.created_at,
        stats=UserStats(
            cards_count=cards_count,
            likes_received=likes_received,
            public_collections_count=public_collections_count,
        ),
    )


async def get_my_profile(session: AsyncSession, user: User) -> ProfileMe:
    public = await get_profile(session, user)
    return ProfileMe(**public.model_dump(), email=user.email)


async def update_profile(session: AsyncSession, user: User, data: ProfileUpdate) -> None:
    if "username" in data.model_fields_set:
        assert data.username is not None
        username = data.username.lower()
        if username != user.username:
            existing = await get_by_username(session, username)
            if existing is not None and existing.id != user.id:
                raise UserAlreadyExistsError("username")
            user.username = username
    if "bio" in data.model_fields_set:
        profile = await session.get(UserProfile, user.id)
        if profile is None:
            profile = UserProfile(user_id=user.id)
            session.add(profile)
        profile.bio = data.bio
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if unique_violation_field(exc) == "username":
            raise UserAlreadyExistsError("username") from exc
        raise
    except Exception:
        await session.rollback()
        raise
