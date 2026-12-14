from io import BytesIO
from uuid import UUID

import pytest
from PIL import Image
from sqlmodel import select

from app.modules.cards.model import Card

pytestmark = pytest.mark.asyncio


def _png() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (800, 600), (20, 50, 100)).save(buffer, "PNG")
    return buffer.getvalue()


async def _auth(client) -> dict[str, str]:
    response = await client.post("/auth/register", json={
        "email": "artist@example.com", "username": "artist", "password": "Passw0rd-Example",
    })
    assert response.status_code == 201, response.text
    response = await client.post("/auth/login", json={"login": "artist", "password": "Passw0rd-Example"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_upload_and_get_card(api) -> None:
    client, sessions = api
    headers = await _auth(client)
    response = await client.post(
        "/cards", headers=headers,
        data={"title": "  City lights  ", "description": "Evening photo", "crop_x": "0", "crop_y": "0",
              "crop_width": "400", "crop_height": "300"},
        files={"image": ("photo.png", _png(), "image/png")},
    )
    assert response.status_code == 201, response.text
    card = response.json()
    UUID(card["id"])
    assert card["title"] == "City lights"
    assert (card["width"], card["height"]) == (400, 300)
    assert card["author_username"] == "artist"

    public_response = await client.get(f"/cards/{card['id']}")
    assert public_response.status_code == 200
    assert public_response.json()["id"] == card["id"]
    for key in ("image_url", "preview_url"):
        image_response = await client.get(card[key])
        assert image_response.status_code == 200
        with Image.open(BytesIO(image_response.content)) as img:
            assert img.format == "WEBP"

    async with sessions() as session:
        stored = (await session.execute(select(Card).where(Card.id == UUID(card["id"])))).scalar_one()
        assert stored.width == 400


async def test_upload_requires_auth(api) -> None:
    client, _ = api
    response = await client.post("/cards", data={"title": "No auth"}, files={"image": ("a.png", _png())})
    assert response.status_code == 401


async def test_rejects_bad_image_without_creating_card(api) -> None:
    client, sessions = api
    headers = await _auth(client)
    response = await client.post("/cards", headers=headers, data={"title": "Broken"},
                                 files={"image": ("bad.png", b"not png", "image/png")})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_image"
    async with sessions() as session:
        assert (await session.execute(select(Card))).all() == []


async def test_missing_card(api) -> None:
    client, _ = api
    response = await client.get("/cards/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404


async def test_invalid_partial_crop(api) -> None:
    client, _ = api
    headers = await _auth(client)
    response = await client.post("/cards", headers=headers, data={"title": "Crop", "crop_x": "1"},
                                 files={"image": ("a.png", _png(), "image/png")})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_crop"


async def test_whitespace_title_rejected(api) -> None:
    client, _ = api
    headers = await _auth(client)
    response = await client.post("/cards", headers=headers, data={"title": "   "},
                                 files={"image": ("a.png", _png(), "image/png")})
    assert response.status_code == 422
