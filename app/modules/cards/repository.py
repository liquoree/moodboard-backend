from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.modules.cards.model import Card
from app.modules.users.model import User


async def get_card_with_author(session: AsyncSession, card_id: UUID) -> tuple[Card, User] | None:
    result = await session.execute(
        select(Card, User).join(User, col(Card.author_id) == col(User.id)).where(Card.id == card_id)
    )
    return result.one_or_none()