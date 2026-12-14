from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials

from app.modules.auth.dependencies import SessionDep, bearer_scheme, get_current_user
from app.modules.users.model import User


async def get_optional_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    if credentials is None:
        return None
    return await get_current_user(session, credentials)


OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]
