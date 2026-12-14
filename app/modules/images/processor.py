import warnings
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
PREVIEW_MAX_SIDE = 720
ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})


class ImageValidationError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class Crop:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class ProcessedImage:
    original: bytes
    preview: bytes
    width: int
    height: int


def _webp_bytes(image: Image.Image, quality: int) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="WEBP", quality=quality, method=5, exif=b"", icc_profile=b"")
    return buffer.getvalue()


def process_image(content: bytes, crop: Crop | None = None) -> ProcessedImage:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ImageValidationError("image_too_large")
    if not content:
        raise ImageValidationError("invalid_image")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise ImageValidationError("unsupported_image_format")
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise ImageValidationError("image_too_many_pixels")
                image.load()
                oriented = ImageOps.exif_transpose(image)
                if crop is not None:
                    if (crop.x < 0 or crop.y < 0 or crop.width <= 0 or crop.height <= 0
                            or crop.x + crop.width > oriented.width or crop.y + crop.height > oriented.height):
                        raise ImageValidationError("invalid_crop")
                    oriented = oriented.crop((crop.x, crop.y, crop.x + crop.width, crop.y + crop.height))

                has_alpha = "A" in oriented.getbands() or "transparency" in oriented.info
                normalized = oriented.convert("RGBA" if has_alpha else "RGB")
                preview = normalized.copy()
                preview.thumbnail((PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE), Image.Resampling.LANCZOS)
                return ProcessedImage(
                    original=_webp_bytes(normalized, 92),
                    preview=_webp_bytes(preview, 80),
                    width=normalized.width,
                    height=normalized.height,
                )
    except ImageValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageValidationError("image_too_many_pixels") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError("invalid_image") from exc
