"""Local/object-storage abstraction for claim documents with traversal protection."""

from __future__ import annotations

import uuid
from pathlib import Path


class LocalObjectStorage:
    def __init__(self, root_dir: str | Path) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, claim_id: str, safe_filename: str, content: bytes) -> str:
        ext = Path(safe_filename).suffix.lower() or ".bin"
        key = f"{claim_id}/{uuid.uuid4().hex}{ext}"
        dest = (self.root / key).resolve()
        if not str(dest).startswith(str(self.root)):
            raise ValueError("Resolved storage path escapes storage root.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return key

    def get_bytes(self, storage_key: str) -> bytes:
        target = (self.root / storage_key).resolve()
        if not str(target).startswith(str(self.root)):
            raise ValueError("Storage key escapes storage root.")
        return target.read_bytes()

    def exists(self, storage_key: str) -> bool:
        target = (self.root / storage_key).resolve()
        return str(target).startswith(str(self.root)) and target.is_file()
