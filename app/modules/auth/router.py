from fastapi import APIRouter, HTTPException, status

from app.modules.auth.dependencies import CurrentUserDep, SessionDep
from app.modules.auth.service import authenticate_user, register_user
from app.modules.auth.tokens import create_access_token
from app.modules.files.storage import get_file_url
from app.modules.users.exceptions import UserAlreadyExistsError
from app.modules.users.model import User
from app.modules.users.schemas import TokenResponse, UserCreate, UserLogin, UserMe, UserPublic
from app.settings import settings

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_public(user: User) -> UserPublic:
    return UserPublic(id=user.id, username=user.username, avatar_url=get_file_url(user.avatar_image_key))


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Email or username already registered"}},
)
async def register(data: UserCreate, session: SessionDep) -> UserPublic:
    try:
        user = await register_user(session, data)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "user_already_exists", "field": exc.field},
        ) from exc
    return _to_public(user)


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, session: SessionDep) -> TokenResponse:
    user = await authenticate_user(session, data)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_credentials"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.JWT_ACCESS_TTL_MINUTES * 60,
    )


@router.get("/me", response_model=UserMe)
async def get_me(user: CurrentUserDep) -> UserMe:
    return UserMe(**_to_public(user).model_dump(), email=user.email)
