from pathlib import Path
import hashlib
import hmac
import time
from urllib.parse import quote

from app.core.config import settings


def media_url(path: str | Path | None) -> str | None:
    if not path:
        return None
    resolved = Path(path).resolve()
    storage_root = settings.STORAGE_ROOT.resolve()
    try:
        relative = resolved.relative_to(storage_root)
    except ValueError as error:
        raise ValueError("Media path is outside configured storage") from error
    relative_path = relative.as_posix()
    if relative.parts[0] in {"work", "temp", "audio", "uploads"}:
        raise ValueError("Private processing files cannot be shared")
    expires = int(time.time()) + settings.MEDIA_URL_TTL_SECONDS
    signature = media_signature(relative_path, expires)
    return f"/media/{quote(relative_path)}?expires={expires}&signature={signature}"


def media_signature(relative_path: str, expires: int) -> str:
    message = f"media\n{expires}\n{relative_path}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()
