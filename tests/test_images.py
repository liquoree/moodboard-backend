from io import BytesIO

import pytest
from PIL import Image

from app.modules.images.processor import Crop, ImageValidationError, MAX_UPLOAD_BYTES, process_image


def _image_bytes(*, mode: str = "RGB", size: tuple[int, int] = (1200, 900)) -> bytes:
    buffer = BytesIO()
    color = (50, 100, 150, 100) if mode == "RGBA" else (50, 100, 150)
    Image.new(mode, size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_original_preview_and_dimensions() -> None:
    output = process_image(_image_bytes())
    assert output.width == 1200 and output.height == 900
    for data, expected_size in ((output.original, (1200, 900)), (output.preview, (720, 540))):
        with Image.open(BytesIO(data)) as img:
            assert img.format == "WEBP"
            assert img.size == expected_size


def test_transparent_image_remains_transparent() -> None:
    output = process_image(_image_bytes(mode="RGBA", size=(80, 60)))
    with Image.open(BytesIO(output.original)) as img:
        assert img.mode == "RGBA"
        assert img.size == (80, 60)


def test_crop_applies_before_thumbnail() -> None:
    output = process_image(_image_bytes(size=(300, 200)), Crop(50, 20, 100, 80))
    assert (output.width, output.height) == (100, 80)
    with Image.open(BytesIO(output.original)) as img:
        assert img.size == (100, 80)


@pytest.mark.parametrize("data", [b"", b"not an image", b"%PDF-1.6 fake"])
def test_invalid_file(data: bytes) -> None:
    with pytest.raises(ImageValidationError) as exc:
        process_image(data)
    assert exc.value.code == "invalid_image"


def test_oversized_file() -> None:
    with pytest.raises(ImageValidationError) as exc:
        process_image(b"a" * (MAX_UPLOAD_BYTES + 1))
    assert exc.value.code == "image_too_large"


def test_invalid_crop() -> None:
    with pytest.raises(ImageValidationError) as exc:
        process_image(_image_bytes(size=(40, 30)), Crop(30, 20, 20, 20))
    assert exc.value.code == "invalid_crop"


def test_unsupported_gif() -> None:
    buffer = BytesIO()
    Image.new("RGB", (40, 40)).save(buffer, format="GIF")
    with pytest.raises(ImageValidationError) as exc:
        process_image(buffer.getvalue())
    assert exc.value.code == "unsupported_image_format"


def test_exif_orientation_is_applied() -> None:
    buffer = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (40, 20), (10, 20, 30)).save(buffer, format="JPEG", exif=exif)
    output = process_image(buffer.getvalue())
    assert (output.width, output.height) == (20, 40)
    with Image.open(BytesIO(output.original)) as img:
        assert img.size == (20, 40)
        assert not img.getexif()
