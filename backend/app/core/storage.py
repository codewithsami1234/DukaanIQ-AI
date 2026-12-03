from pathlib import Path
from typing import Protocol


class FileStorage(Protocol):
    """Local stand-in for object storage. S3 is not connected."""

    def save(self, key: str, data: bytes) -> str: ...


class LocalFileStorage:
    """Writes under a local directory. Nothing in the API calls this, and S3 is not used.

    On a host with an ephemeral disk, files saved here disappear when the process
    is replaced. Do not put shop records in this directory.
    """

    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            from app.core.config import get_settings

            configured = get_settings().local_storage_dir.strip()
            root = Path(configured) if configured else Path(__file__).resolve().parents[2] / "storage"
        self.root = root

    def save(self, key: str, data: bytes) -> str:
        safe = Path(key).name
        if not safe or safe in {".", ".."}:
            raise ValueError("Invalid storage key.")
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.root / safe
        target.write_bytes(data)
        return str(target)
