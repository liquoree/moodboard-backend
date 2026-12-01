import os
import tempfile
from pathlib import Path
from urllib.parse import quote

from app.settings import settings

STORAGE_DIR = settings.STORAGE_DIR.resolve()
MEDIA_URL_PREFIX = "/media"


def _get_file_path(key: str) -> Path:
    if not key or "\\" in key or any(part in ("", ".", "..") for part in key.split("/")):
        raise ValueError("Invalid file key")

    path = (STORAGE_DIR / key).resolve()
    if not path.is_relative_to(STORAGE_DIR):
        raise ValueError("File path is outside storage directory")
    return path


def save_file(key: str, content: bytes) -> None:
    path = _get_file_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_name = tempfile.mkstemp(dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(content)
        os.link(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def delete_file(key: str) -> None:
    path = _get_file_path(key)
    path.unlink(missing_ok=True)


def get_file_url(key: str) -> str:
    _get_file_path(key)
    return f"{MEDIA_URL_PREFIX}/{quote(key, safe='/')}"
