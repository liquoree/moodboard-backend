from io import BytesIO
from uuid import UUID

import pytest
from PIL import Image
from sqlmodel import select

from app.modules.cards.model import Card
from app.modules.likes.model import Like
from app.modules.tags.model import CardTag, Tag

pytestmark = pytest.mark.asyncio


def _image() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (320, 240), (40, 100, 160)).save(buffer, "PNG")
    return buffer.getvalue()


async def _auth(client, username: str) -> tuple[dict[str, str], str]:
    response = await client.post("/auth/register", json={
        "email": f"{username}@example.com", "username": username, "password": "Passw0rd-Example",
    })
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]
    login = await client.post("/auth/login", json={"login": username, "password": "Passw0rd-Example"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}, user_id


async def _upload(client, headers, title: str, tags: str = "", description: str = "") -> dict:
    response = await client.post(
        "/cards", headers=headers, data={"title": title, "tags": tags, "description": description},
        files={"image": ("photo.png", _image(), "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_feed_pagination_and_search(api) -> None:
    client, _ = api
    headers, user_id = await _auth(client, "first")
    await _upload(client, headers, "Night sky", tags="space, sky")
    await _upload(client, headers, "Mountain lake", tags="nature")
    await _upload(client, headers, "Sky garden", tags="sky")

    page = (await client.get("/cards", params={"limit": 2})).json()
    assert len(page["items"]) == 2
    assert page["next_cursor"] is not None
    second_page = (await client.get("/cards", params={"limit": 2, "cursor": page["next_cursor"]})).json()
    assert len(second_page["items"]) == 1
    assert second_page["next_cursor"] is None
    assert len({c["id"] for c in page["items"] + second_page["items"]}) == 3

    sky = (await client.get("/cards", params={"q": "sky"})).json()["items"]
    assert {item["title"] for item in sky} == {"Night sky", "Sky garden"}
    by_tag = (await client.get("/cards", params={"tag": "SKY"})).json()["items"]
    assert {item["title"] for item in by_tag} == {"Night sky", "Sky garden"}
    by_author = (await client.get("/cards", params={"author_id": user_id})).json()["items"]
    assert len(by_author) == 3
    assert (await client.get("/cards", params={"q": "nothing-matches"})).json()["items"] == []
    mine = (await client.get("/cards/mine", headers=headers)).json()["items"]
    assert len(mine) == 3
    assert (await client.get("/cards/mine")).status_code == 401


async def test_tags_normalization_and_list(api) -> None:
    client, sessions = api
    headers, _ = await _auth(client, "tagger")
    first = await _upload(client, headers, "Picture A", "  NATURE, Nature, landscape  ")
    await _upload(client, headers, "Picture B", "nature")
    assert first["tags"] == ["landscape", "nature"]
    tags = (await client.get("/tags")).json()
    assert {item["name"]: item["cards_count"] for item in tags} == {"nature": 2, "landscape": 1}
    tagged = (await client.get("/tags/NATURE/cards")).json()
    assert len(tagged["items"]) == 2
    async with sessions() as session:
        names = (await session.execute(select(Tag.name))).scalars().all()
        assert set(names) == {"nature", "landscape"}


async def test_update_permissions_and_tag_replacement(api) -> None:
    client, _ = api
    author, _ = await _auth(client, "author")
    stranger, _ = await _auth(client, "stranger")
    card = await _upload(client, author, "Old title", "old-tag", "Something")
    path = f"/cards/{card['id']}"

    assert (await client.patch(path, json={"title": "Nope"})).status_code == 401
    assert (await client.patch(path, headers=stranger, json={"title": "Nope"})).status_code == 403
    response = await client.patch(path, headers=author, json={
        "title": "  New title  ", "description": None, "tags": [" Travel ", "SKY", "travel"],
    })
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "New title"
    assert response.json()["description"] is None
    assert response.json()["tags"] == ["sky", "travel"]
    assert (await client.get("/cards", params={"tag": "old-tag"})).json()["items"] == []
    assert len((await client.get("/cards", params={"tag": "travel"})).json()["items"]) == 1
    cleared = await client.patch(path, headers=author, json={"tags": []})
    assert cleared.status_code == 200
    assert cleared.json()["tags"] == []


async def test_update_validation(api) -> None:
    client, _ = api
    headers, _ = await _auth(client, "editor")
    card = await _upload(client, headers, "Title")
    path = f"/cards/{card['id']}"
    for payload in ({"title": None}, {"title": "   "}, {"tags": None}, {"tags": ["invalid tag!"]}):
        assert (await client.patch(path, headers=headers, json=payload)).status_code == 422
    for tags in ("invalid tag!", ",nature", "a," + ",".join("tag" + str(i) for i in range(10))):
        response = await client.post("/cards", headers=headers, data={"title": "Bad", "tags": tags},
                                     files={"image": ("a.png", _image(), "image/png")})
        assert response.status_code == 422, response.text


async def test_likes_are_idempotent_and_counted(api) -> None:
    client, _ = api
    author, _ = await _auth(client, "author")
    visitor, _ = await _auth(client, "visitor")
    card = await _upload(client, author, "Photo")
    path = f"/cards/{card['id']}/like"
    assert (await client.put(path)).status_code == 401
    for _ in range(2):
        response = await client.put(path, headers=visitor)
        assert response.status_code == 200, response.text
        assert response.json() == {"liked": True, "likes_count": 1}
    assert (await client.get(f"/cards/{card['id']}")).json()["likes_count"] == 1
    liked = (await client.get("/cards/liked", headers=visitor)).json()["items"]
    assert len(liked) == 1 and liked[0]["id"] == card["id"]
    assert (await client.get("/cards/liked")).status_code == 401
    response = await client.put(path, headers=author)
    assert response.json()["likes_count"] == 2
    for _ in range(2):
        response = await client.delete(path, headers=visitor)
        assert response.json() == {"liked": False, "likes_count": 1}
    assert (await client.get("/cards")).json()["items"][0]["likes_count"] == 1
    assert (await client.get("/cards/liked", headers=visitor)).json()["items"] == []


async def test_delete_card_removes_db_relations_and_media(api) -> None:
    client, sessions = api
    author, _ = await _auth(client, "author")
    visitor, _ = await _auth(client, "visitor")
    card = await _upload(client, author, "Photo", "test,delete")
    path = f"/cards/{card['id']}"
    assert (await client.put(path + "/like", headers=visitor)).status_code == 200
    assert (await client.delete(path, headers=visitor)).status_code == 403
    response = await client.delete(path, headers=author)
    assert response.status_code == 204, response.text
    assert (await client.get(path)).status_code == 404
    assert (await client.get(card["image_url"])).status_code == 404
    assert (await client.get(card["preview_url"])).status_code == 404
    assert (await client.put(path + "/like", headers=visitor)).status_code == 404
    async with sessions() as session:
        card_id = UUID(card["id"])
        assert await session.get(Card, card_id) is None
        assert (await session.execute(select(Like).where(Like.card_id == card_id))).all() == []
        assert (await session.execute(select(CardTag).where(CardTag.card_id == card_id))).all() == []


async def test_invalid_cursor_and_missing_card(api) -> None:
    client, _ = api
    headers, _ = await _auth(client, "reader")
    assert (await client.get("/cards", params={"cursor": "!invalid!"})).status_code == 422
    assert (await client.get("/tags/sky/cards", params={"cursor": "!invalid!"})).status_code == 422
    assert (await client.get("/cards", params={"limit": 51})).status_code == 422
    assert (await client.get("/cards", params={"tag": "bad tag!"})).status_code == 422
    missing = "00000000-0000-0000-0000-000000000001"
    assert (await client.patch(f"/cards/{missing}", json={}, headers=headers)).status_code == 404
    assert (await client.delete(f"/cards/{missing}", headers=headers)).status_code == 404
