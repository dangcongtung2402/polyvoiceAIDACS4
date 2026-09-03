from pathlib import Path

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
    return "/media/" + relative.as_posix()
