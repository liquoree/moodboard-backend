import base64
import binascii
import json
from datetime import datetime
from uuid import UUID

from app.modules.cards.model import Card


class InvalidCursorError(ValueError):
    pass


def encode_cursor(card: Card) -> str:
    payload = json.dumps([card.created_at.isoformat(), str(card.id)], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> tuple[datetime, UUID]:
    if not value or len(value) > 256:
        raise InvalidCursorError
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        payload = json.loads(decoded)
        if not isinstance(payload, list) or len(payload) != 2 or not all(isinstance(v, str) for v in payload):
            raise InvalidCursorError
        timestamp = datetime.fromisoformat(payload[0])
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise InvalidCursorError
        return timestamp, UUID(payload[1])
    except (ValueError, TypeError, binascii.Error, UnicodeDecodeError) as exc:
        raise InvalidCursorError from exc
