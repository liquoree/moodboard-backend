from io import BytesIO

import pytest
from PIL import Image

pytestmark = pytest.mark.asyncio


def _image() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (40, 40), "#4e91e8").save(buffer, "PNG")
    return buffer.getvalue()


async def _register(client, username: str) -> dict[str, str]:
    response = await client.post("/auth/register", json={
        "email": f"{username}@example.com", "username": username, "password": "Passw0rd-Example",
    })
    assert response.status_code == 201, response.text
    login = await client.post("/auth/login", json={"login": username, "password": "Passw0rd-Example"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _upload(client, headers, title: str) -> dict:
    response = await client.post(
        "/cards", headers=headers, data={"title": title, "tags": "sort-test"},
        files={"image": ("sort.png", _image(), "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _all_sorted(client, sort: str) -> list[dict]:
    items: list[dict] = []
    cursor = None
    for _ in range(10):
        params = {"sort": sort, "limit": 2, "tag": "sort-test"}
        if cursor is not None:
            params["cursor"] = cursor
        response = await client.get("/cards", params=params)
        assert response.status_code == 200, response.text
        payload = response.json()
        items.extend(payload["items"])
        cursor = payload["next_cursor"]
        if cursor is None:
            return items
    pytest.fail("pagination did not finish")


async def test_feed_sorting_and_cursor_pagination(api) -> None:
    client, _ = api
    author = await _register(client, "sortauthor")
    cards = [await _upload(client, author, title) for title in ["A", "B", "C", "D"]]
    liker1 = await _register(client, "sortliker1")
    liker2 = await _register(client, "sortliker2")
    liker3 = await _register(client, "sortliker3")

    for card_index, liked_by in [(0, liker1), (1, liker1), (1, liker2), (1, liker3), (2, liker1), (2, liker2)]:
        response = await client.put(f"/cards/{cards[card_index]['id']}/like", headers=liked_by)
        assert response.status_code == 200, response.text

    newest = await _all_sorted(client, "newest")
    oldest = await _all_sorted(client, "oldest")
    popular = await _all_sorted(client, "popular")
    assert [card["title"] for card in newest] == ["D", "C", "B", "A"]
    assert [card["title"] for card in oldest] == ["A", "B", "C", "D"]
    assert [card["title"] for card in popular] == ["B", "C", "A", "D"]
    for items in (newest, oldest, popular):
        assert len(items) == 4
        assert len({card["id"] for card in items}) == 4


async def test_sort_input_and_cursor_validation(api) -> None:
    client, _ = api
    response = await client.get("/cards", params={"sort": "unknown"})
    assert response.status_code == 422
    response = await client.get("/cards", params={"sort": "popular", "cursor": "bad-cursor"})
    assert response.status_code == 422
