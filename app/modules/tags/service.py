from uuid import UUID, uuid4

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.modules.tags.model import CardTag, Tag

MAX_CARD_TAGS = 10


class InvalidTagError(ValueError):
    def __init__(self) -> None:
        super().__init__("invalid_tags")


def normalize_tag(value: str) -> str:
    name = value.strip().removeprefix("#").strip().lower()
    if not name or len(name) > 50 or not name[0].isalnum():
        raise InvalidTagError()
    if not all(char.isalnum() or char in "_-" for char in name):
        raise InvalidTagError()
    return name


def normalize_tags(values: list[str]) -> list[str]:
    if len(values) > MAX_CARD_TAGS:
        raise InvalidTagError()
    result = list(dict.fromkeys(normalize_tag(value) for value in values))
    if len(result) > MAX_CARD_TAGS:
        raise InvalidTagError()
    return result


async def replace_card_tags(session: AsyncSession, card_id: UUID, names: list[str]) -> None:
    await session.execute(delete(CardTag).where(CardTag.card_id == card_id))
    if not names:
        return

    await session.execute(
        insert(Tag.__table__).values([{"id": uuid4(), "name": name} for name in names]).on_conflict_do_nothing(
            constraint="uq_tags_name"
        )
    )
    tags = (await session.execute(select(Tag).where(Tag.name.in_(names)))).scalars().all()
    await session.execute(
        insert(CardTag.__table__).values(
            [{"card_id": card_id, "tag_id": tag.id} for tag in tags]
        ).on_conflict_do_nothing()
    )
