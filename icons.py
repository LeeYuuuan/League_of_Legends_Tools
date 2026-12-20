"""Shared disk cache for public summoner profile images."""
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile

from http_client import HttpError
from sqlite_store import default_path


def profile_icon(source, icon_id, directory=None):
    if type(icon_id) is not int or not 0 <= icon_id <= 99999999:
        return None
    folder = Path(directory) if directory else default_path().parent / "icons"
    path = folder / f"{icon_id}.jpg"
    try:
        if path.is_file():
            content = path.read_bytes()
            if content.startswith(b"\xff\xd8\xff"):
                return content
        content = source.profile_icon(icon_id)
        if not content or not content.startswith(b"\xff\xd8\xff"):
            return None
        folder.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=folder, delete=False) as tmp:
            tmp.write(content)
        try:
            Path(tmp.name).replace(path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return content
    except (OSError, ValueError, HttpError, HTTPException):
        return None

