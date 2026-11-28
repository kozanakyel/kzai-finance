"""A bucket in memory, for tests: the same methods as the R2 store, nothing on disk."""
from __future__ import annotations

from app.shared.errors import ExternalAPIError


class MemoryStore:
    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        if key.startswith("/") or ".." in key.split("/"):
            raise ExternalAPIError(f"the store refused {key}")
        self.files[key] = (bytes(data), content_type)
        return key

    async def get(self, key: str) -> bytes:
        if key not in self.files:
            raise ExternalAPIError(f"the store has no {key}")
        return self.files[key][0]

    async def exists(self, key: str) -> bool:
        return key in self.files

    async def delete_prefix(self, prefix: str) -> int:
        prefix = prefix.rstrip("/") + "/"
        gone = [k for k in self.files if k.startswith(prefix)]
        for key in gone:
            del self.files[key]
        return len(gone)

    def location(self, key: str) -> str:
        return f"memory://{key}"

    def content_type(self, key: str) -> str:
        return self.files[key][1]
