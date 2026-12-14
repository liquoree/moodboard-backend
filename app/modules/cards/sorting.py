import base64
import binascii
import json
from datetime import datetime
from typing import Literal, TypeAlias
from uuid import UUID

from app.modules.cards.model import Card
from app.modules.cards.pagination import InvalidCursorError

CardSort: TypeAlias = Literal["newest", "oldest", "popular"]


def encode_popular_cursor(card: Card, likes_count: int) -> str:
    payload = json.dumps(
        [likes_count, card.created_at.isoformat(), str(card.id)], separators=(",", ":")
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_popular_cursor(value: str) -> tuple[int, datetime, UUID]:
    if not value or len(value) > 256:
        raise InvalidCursorError
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        payload = json.loads(raw)
        if not isinstance(payload, list) or len(payload) != 3:
            raise InvalidCursorError
        count, timestamp_raw, card_id_raw = payload
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise InvalidCursorError
        if not isinstance(timestamp_raw, str) or not isinstance(card_id_raw, str):
            raise InvalidCursorError
        timestamp = datetime.fromisoformat(timestamp_raw)
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise InvalidCursorError
        return count, timestamp, UUID(card_id_raw)
    except (ValueError, TypeError, binascii.Error, UnicodeDecodeError) as exc:
        raise InvalidCursorError from exc
