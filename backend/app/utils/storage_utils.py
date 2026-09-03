import shutil
from pathlib import Path


def remove_storage_tree(path: Path, storage_root: Path) -> None:
    """Remove one generated storage subtree without allowing broad deletion."""
    resolved_root = storage_root.resolve()
    resolved_path = path.resolve()
    try:
        relative = resolved_path.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError("Cleanup path is outside configured storage") from error
    if not relative.parts:
        raise ValueError("Refusing to remove the storage root")
    if resolved_path.is_dir():
        shutil.rmtree(resolved_path)


def storage_tree_size(path: Path, storage_root: Path) -> int:
    """Measure a storage subtree after validating it is below the storage root."""
    resolved_root = storage_root.resolve()
    resolved_path = path.resolve()
    try:
        relative = resolved_path.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError("Storage path is outside configured storage") from error
    if not relative.parts or not resolved_path.exists():
        return 0
    if resolved_path.is_file():
        return resolved_path.stat().st_size
    return sum(item.stat().st_size for item in resolved_path.rglob("*") if item.is_file())
