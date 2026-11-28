from pathlib import Path
from typing import Protocol


class FileStorage(Protocol):
    """Local stand-in for object storage. S3 is not connected."""

    def save(self, key: str, data: bytes) -> str: ...


class LocalFileStorage:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parents[2] / "storage"

    def save(self, key: str, data: bytes) -> str:
        safe = Path(key).name
        if not safe or safe in {".", ".."}:
            raise ValueError("Invalid storage key.")
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.root / safe
        target.write_bytes(data)
        return str(target)
