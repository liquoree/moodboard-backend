from io import BytesIO
from uuid import UUID

import pytest
from PIL import Image
from sqlmodel import select

from app.modules.collections.model import Collection, CollectionCard
from app.modules.user_profiles.model import UserProfile

pytestmark = pytest.mark.asyncio


def _image() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (320, 240), (120, 35, 75)).save(buffer, "PNG")
    return buffer.getvalue()


async def _auth(client, username: str) -> tuple[dict[str, str], str]:
    registered = await client.post("/auth/register", json={
        "email": f"{username}@example.com", "username": username, "password": "Passw0rd-Example",
    })
    assert registered.status_code == 201, registered.text
    token = await client.post("/auth/login", json={"login": username, "password": "Passw0rd-Example"})
    assert token.status_code == 200, token.text
    return {"Authorization": f"Bearer {token.json()['access_token']}"}, registered.json()["id"]


async def _card(client, headers, title: str) -> dict:
    response = await client.post(
        "/cards", headers=headers, data={"title": title, "tags": "nature"},
        files={"image": ("photo.png", _image(), "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_collection_privacy_and_membership(api) -> None:
    client, sessions = api
    owner, owner_id = await _auth(client, "collector")
    visitor, _ = await _auth(client, "visitor")
    card = await _card(client, visitor, "Shared card")

    created = await client.post("/collections", json={"title": "  Inspiration  "}, headers=owner)
    assert created.status_code == 201, created.text
    collection = created.json()
    collection_id = collection["id"]
    path = f"/collections/{collection_id}"
    assert collection["title"] == "Inspiration"
    assert collection["owner_id"] == owner_id
    assert collection["is_public"] is False
    assert collection["cover_url"] is None
    assert collection["cards_count"] == 0
    assert (await client.get(path)).status_code == 404
    assert (await client.get(path, headers=visitor)).status_code == 404
    assert (await client.get(path, headers=owner)).status_code == 200
    assert (await client.get(path + "/cards")).status_code == 404
    assert (await client.get("/collections")).json()["total"] == 0
    assert (await client.get("/collections/mine", headers=owner)).json()["total"] == 1
    assert (await client.patch(path, json={"title": "Broken"}, headers=visitor)).status_code == 403
    assert (await client.put(path + f"/cards/{card['id']}", headers=visitor)).status_code == 403

    for _ in range(2):
        added = await client.put(path + f"/cards/{card['id']}", headers=owner)
        assert added.status_code == 200, added.text
        assert added.json()["cards_count"] == 1
        assert added.json()["cover_url"] == card["preview_url"]
    contents = await client.get(path + "/cards", headers=owner)
    assert contents.status_code == 200, contents.text
    assert contents.json()["total"] == 1
    assert contents.json()["items"][0]["id"] == card["id"]

    published = await client.patch(path, json={"title": "Public inspiration", "is_public": True}, headers=owner)
    assert published.status_code == 200, published.text
    assert published.json()["is_public"] is True
    assert (await client.get(path)).status_code == 200
    assert (await client.get(path + "/cards")).json()["total"] == 1
    assert (await client.get("/collections")).json()["total"] == 1
    assert (await client.get("/users/collector/collections")).json()["total"] == 1

    assert (await client.delete(path + f"/cards/{card['id']}", headers=owner)).status_code == 204
    assert (await client.delete(path + f"/cards/{card['id']}", headers=owner)).status_code == 204
    empty = (await client.get(path)).json()
    assert empty["cards_count"] == 0
    assert empty["cover_url"] is None
    async with sessions() as session:
        assert (await session.execute(select(CollectionCard))).scalars().all() == []

    assert (await client.delete(path, headers=visitor)).status_code == 403
    assert (await client.delete(path, headers=owner)).status_code == 204
    assert (await client.get(path)).status_code == 404
    async with sessions() as session:
        assert await session.get(Collection, UUID(collection_id)) is None


async def test_collection_validation_and_cascade(api) -> None:
    client, sessions = api
    user, _ = await _auth(client, "creator")
    assert (await client.post("/collections", json={"title": "Example"})).status_code == 401
    for title in ("", "  "):
        assert (await client.post("/collections", json={"title": title}, headers=user)).status_code == 422
    collection = (await client.post("/collections", json={"title": "My set"}, headers=user)).json()
    path = f"/collections/{collection['id']}"
    assert (await client.patch(path, json={"title": None}, headers=user)).status_code == 422
    assert (await client.patch(path, json={"is_public": None}, headers=user)).status_code == 422
    assert (await client.put(path + "/cards/00000000-0000-0000-0000-000000000001", headers=user)).status_code == 404

    card = await _card(client, user, "Reference")
    assert (await client.put(path + f"/cards/{card['id']}", headers=user)).status_code == 200
    assert (await client.delete(f"/cards/{card['id']}", headers=user)).status_code == 204
    result = (await client.get(path, headers=user)).json()
    assert result["cards_count"] == 0 and result["cover_url"] is None
    async with sessions() as session:
        assert (await session.execute(select(CollectionCard))).scalars().all() == []


async def test_collection_card_pagination(api) -> None:
    client, _ = api
    owner, _ = await _auth(client, "boardmaker")
    created = (await client.post("/collections", json={"title": "Board", "is_public": True}, headers=owner)).json()
    for i in range(3):
        card = await _card(client, owner, f"Card {i}")
        response = await client.put(f"/collections/{created['id']}/cards/{card['id']}", headers=owner)
        assert response.status_code == 200
    first = (await client.get(f"/collections/{created['id']}/cards", params={"limit": 2})).json()
    second = (await client.get(f"/collections/{created['id']}/cards", params={"limit": 2, "offset": 2})).json()
    assert first["total"] == second["total"] == 3
    assert len(first["items"]) == 2 and len(second["items"]) == 1
    assert len({c["id"] for c in first["items"] + second["items"]}) == 3
    assert (await client.get("/collections", params={"limit": 0})).status_code == 422


async def test_profile_edit_stats_and_avatar(api) -> None:
    client, sessions = api
    owner, owner_id = await _auth(client, "artist")
    visitor, _ = await _auth(client, "fan")
    me = await client.get("/users/me", headers=owner)
    assert me.status_code == 200, me.text
    old_avatar = me.json()["avatar_url"]
    assert me.json()["email"] == "artist@example.com"
    assert me.json()["bio"] is None
    assert me.json()["stats"]["cards_count"] == 0
    assert (await client.get("/users/me")).status_code == 401

    changed = await client.patch("/users/me", headers=owner, json={
        "username": "NewArtist", "bio": "  I paint landscapes  ",
    })
    assert changed.status_code == 200, changed.text
    assert changed.json()["username"] == "newartist"
    assert changed.json()["bio"] == "I paint landscapes"
    public = await client.get("/users/NEWARTIST")
    assert public.status_code == 200, public.text
    assert "email" not in public.json()
    assert (await client.get("/users/artist")).status_code == 404
    assert (await client.get("/users/missing")).status_code == 404

    card = await _card(client, owner, "Sunset")
    assert (await client.put(f"/cards/{card['id']}/like", headers=visitor)).status_code == 200
    assert (await client.post("/collections", headers=owner, json={
        "title": "Open set", "is_public": True,
    })).status_code == 201
    assert (await client.post("/collections", headers=owner, json={"title": "Private set"})).status_code == 201
    public = (await client.get("/users/newartist")).json()
    assert public["id"] == owner_id
    assert public["stats"] == {"cards_count": 1, "likes_received": 1, "public_collections_count": 1}
    assert (await client.get("/users/newartist/cards")).json()["items"][0]["id"] == card["id"]
    assert (await client.get("/users/newartist/collections")).json()["total"] == 1

    upload = await client.put(
        "/users/me/avatar", headers=owner, files={"image": ("avatar.png", _image(), "image/png")},
    )
    assert upload.status_code == 200, upload.text
    new_avatar = upload.json()["avatar_url"]
    assert new_avatar != old_avatar
    avatar = await client.get(new_avatar)
    assert avatar.status_code == 200
    with Image.open(BytesIO(avatar.content)) as image:
        assert image.size == (256, 256)
        assert image.format == "WEBP"
    assert (await client.get(old_avatar)).status_code == 404
    assert (await client.put("/users/me/avatar", headers=owner,
                             files={"image": ("broken.txt", b"not an image", "text/plain")})).status_code == 422
    assert (await client.get("/users/me", headers=owner)).json()["avatar_url"] == new_avatar

    cleared = await client.patch("/users/me", headers=owner, json={"bio": None})
    assert cleared.status_code == 200
    assert cleared.json()["bio"] is None
    async with sessions() as session:
        profile = await session.get(UserProfile, UUID(owner_id))
        assert profile is not None and profile.bio is None


async def test_profile_username_conflict(api) -> None:
    client, _ = api
    first, _ = await _auth(client, "alice")
    await _auth(client, "bob")
    assert (await client.patch("/users/me", headers=first, json={"username": "BOB"})).status_code == 409
    assert (await client.patch("/users/me", headers=first, json={"username": None})).status_code == 422
    assert (await client.patch("/users/me", headers=first, json={"username": "bad name"})).status_code == 422
    assert (await client.get("/users/alice")).status_code == 200


async def test_health_endpoints(api) -> None:
    client, _ = api
    assert (await client.get("/health/live")).json() == {"status": "ok"}
    ready = await client.get("/health/ready")
    assert ready.status_code == 200, ready.text
    assert ready.json() == {"status": "ok"}
