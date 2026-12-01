from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class StageEnum(str, Enum):
    PRODUCTION = "PRODUCTION"
    STAGING = "STAGING"
    LOCAL = "LOCAL"


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    POSTGRES_DSN: str = "postgresql+asyncpg://user:password@localhost/dbname"
    STAGE: StageEnum = StageEnum.LOCAL
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ACCESS_TTL_MINUTES: int = Field(default=60, gt=0, le=1440)
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    STORAGE_DIR: Path = PROJECT_ROOT / "storage"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
