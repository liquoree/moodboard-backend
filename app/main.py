from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware

from app.modules.auth.router import router as auth_router
from app.modules.cards.router import router as cards_router
from app.modules.collections.router import router as collections_router
from app.modules.files.storage import MEDIA_URL_PREFIX, STORAGE_DIR
from app.modules.health.router import router as health_router
from app.modules.likes.router import router as likes_router
from app.modules.tags.router import router as tags_router
from app.modules.users.profile_router import router as users_router
from app.settings import StageEnum, settings

IS_PROD = settings.STAGE == StageEnum.PRODUCTION

app = FastAPI(
    title="Moodboard API",
    version="1.0.0",
    docs_url=None if IS_PROD else "/docs",
    redoc_url=None if IS_PROD else "/redoc",
    openapi_url=None if IS_PROD else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_headers=["Authorization", "Content-Type"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
app.mount(MEDIA_URL_PREFIX, StaticFiles(directory=STORAGE_DIR), name="media")
app.include_router(auth_router)
app.include_router(cards_router)
app.include_router(likes_router)
app.include_router(tags_router)
app.include_router(collections_router)
app.include_router(users_router)
app.include_router(health_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Moodboard API"}
