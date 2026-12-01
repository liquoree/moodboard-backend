from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from jwt.exceptions import InvalidTokenError

from app.settings import settings

ALGORITHM = "HS256"
ISSUER = "moodboard"


class InvalidAccessTokenError(Exception):
    pass


def create_access_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES),
        "token_type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> UUID:
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["sub", "iss", "iat", "exp", "token_type"]},
        )
        if payload.get("token_type") != "access":
            raise InvalidAccessTokenError
        return UUID(payload["sub"])
    except (InvalidTokenError, TypeError, ValueError) as exc:
        raise InvalidAccessTokenError from exc
