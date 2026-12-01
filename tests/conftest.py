import os
import shutil
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

load_dotenv(Path(__file__).resolve().parents[1] / ".env.test", override=False)

os.environ["JWT_SECRET_KEY"] = "test-secret-not-for-production-1234567890"
TEST_STORAGE_DIR = tempfile.mkdtemp(prefix="moodboard-auth-tests-")
os.environ["STORAGE_DIR"] = TEST_STORAGE_DIR

from app.database.models import SQLModel  # noqa: E402
from app.database.session import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture
async def api() -> AsyncIterator[tuple[httpx.AsyncClient, async_sessionmaker]]:
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set TEST_POSTGRES_DSN to an isolated PostgreSQL test database")

    db_name = make_url(dsn).database
    if not db_name or not db_name.endswith("_test"):
        pytest.fail("TEST_POSTGRES_DSN must point to a dedicated database ending with '_test'")

    engine = create_async_engine(dsn)
    sessions = async_sessionmaker(bind=engine, expire_on_commit=False)

    async def override_session() -> AsyncIterator:
        async with sessions() as session:
            yield session

    try:
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.drop_all)
            await conn.run_sync(SQLModel.metadata.create_all)
        app.dependency_overrides[get_session] = override_session
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            yield client, sessions
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
        shutil.rmtree(TEST_STORAGE_DIR, ignore_errors=True)
        os.makedirs(TEST_STORAGE_DIR, exist_ok=True)
