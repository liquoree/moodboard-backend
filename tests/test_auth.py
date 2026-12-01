import uuid

import pytest
from sqlmodel import select

from app.modules.users.model import User

pytestmark = pytest.mark.asyncio


async def register(client, *, email="alice@example.com", username="alice", password="Passw0rd-Example"):
    return await client.post("/auth/register", json={"email": email, "username": username, "password": password})


async def test_register_creates_user_and_png(api):
    client, sessions = api
    response = await register(client)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["username"] == "alice"
    uuid.UUID(data["id"])
    assert data["avatar_url"].startswith("/media/avatars/")
    assert "email" not in data
    assert "hashed_password" not in data

    avatar = await client.get(data["avatar_url"])
    assert avatar.status_code == 200
    assert avatar.headers["content-type"].startswith("image/png")
    assert avatar.content.startswith(b"\x89PNG\r\n\x1a\n")

    async with sessions() as session:
        result = await session.execute(select(User).where(User.username == "alice"))
        user = result.scalar_one()
        assert user.hashed_password.startswith("$argon2id$")
        assert user.hashed_password != "Passw0rd-Example"


async def test_duplicate_email_is_conflict(api):
    client, _ = api
    assert (await register(client)).status_code == 201
    response = await register(client, email="Alice@example.com", username="another")
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "user_already_exists", "field": "email"}


async def test_duplicate_username_is_conflict(api):
    client, _ = api
    assert (await register(client)).status_code == 201
    response = await register(client, email="another@example.com", username="ALICE")
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "user_already_exists", "field": "username"}


@pytest.mark.parametrize("login", ["alice", "alice@example.com", "ALICE", "Alice@Example.com"])
async def test_login_and_me(api, login):
    client, _ = api
    assert (await register(client)).status_code == 201
    response = await client.post("/auth/login", json={"login": login, "password": "Passw0rd-Example"})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] > 0

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200, me.text
    assert me.json()["username"] == "alice"
    assert me.json()["email"] == "alice@example.com"
    assert "hashed_password" not in me.json()


async def test_invalid_credentials_and_token(api):
    client, _ = api
    assert (await register(client)).status_code == 201
    bad_login = await client.post("/auth/login", json={"login": "alice", "password": "invalid"})
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"]["code"] == "invalid_credentials"
    assert (await client.get("/auth/me")).status_code == 401
    assert (await client.get("/auth/me", headers={"Authorization": "Bearer garbage"})).status_code == 401


async def test_invalid_registration_is_rejected(api):
    client, _ = api
    response = await register(client, email="not-an-email", username="x", password="short")
    assert response.status_code == 422
