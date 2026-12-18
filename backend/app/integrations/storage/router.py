import mimetypes

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.core.exceptions import NotFoundError
from app.integrations.storage import StorageDep
from app.integrations.storage.local import LocalObjectStorage

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/{key:path}", summary="Serve a stored image (local storage only)")
async def serve_media(key: str, storage: StorageDep) -> FileResponse:
    # In production objects are served by the bucket or CDN at MEDIA_PUBLIC_BASE_URL, not by the API.
    if not isinstance(storage, LocalObjectStorage):
        raise NotFoundError("Media not found.")

    path = storage.file_path(key)  # raises NotFoundError for keys that escape the storage root
    if not path.is_file():
        raise NotFoundError("Media not found.")
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=31536000, immutable"})
