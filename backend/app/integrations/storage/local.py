import asyncio
from pathlib import Path

from app.core.exceptions import NotFoundError


class LocalObjectStorage:
    """Development storage on the local disk. Files are served by the API (see router.py).

    Not for production: multiple API instances would not share the directory.
    """

    def __init__(self, root: str, public_base_url: str) -> None:
        self._root = Path(root).resolve()
        self._public_base_url = public_base_url.rstrip("/")

    def _path_for(self, key: str) -> Path:
        path = (self._root / key).resolve()
        # Refuse anything that escapes the storage root (e.g. "../").
        if self._root not in path.parents:
            raise NotFoundError("Media not found.")
        return path

    async def put(self, key: str, data: bytes, content_type: str) -> None:  # noqa: ARG002 - type is served by the route
        path = self._path_for(key)

        def write() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        await asyncio.to_thread(write)

    async def delete(self, key: str) -> None:
        path = self._path_for(key)
        await asyncio.to_thread(path.unlink, True)

    def public_url(self, key: str) -> str:
        return f"{self._public_base_url}/{key}"

    def file_path(self, key: str) -> Path:
        return self._path_for(key)
