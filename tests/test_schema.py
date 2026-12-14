import pytest
from sqlalchemy.exc import IntegrityError

from app.database.models import SQLModel
from app.modules.tags.model import Tag



def test_expected_tables_and_composite_keys() -> None:
    assert {"users", "cards", "tags", "card_tags", "collections", "collection_cards", "likes"} <= set(
        SQLModel.metadata.tables
    )
    for table_name, expected in (
        ("likes", {"user_id", "card_id"}),
        ("card_tags", {"card_id", "tag_id"}),
        ("collection_cards", {"collection_id", "card_id"}),
    ):
        table = SQLModel.metadata.tables[table_name]
        assert {column.name for column in table.primary_key.columns} == expected


@pytest.mark.asyncio
async def test_tag_case_and_unique_constraints(api) -> None:
    _, sessions = api
    async with sessions() as session:
        session.add(Tag(name="nature"))
        await session.commit()

    async with sessions() as session:
        session.add(Tag(name="nature"))
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

    async with sessions() as session:
        session.add(Tag(name="NATURE"))
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()
