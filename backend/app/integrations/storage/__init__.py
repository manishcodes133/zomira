from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import get_settings
from app.integrations.storage.base import ObjectStorage
from app.integrations.storage.local import LocalObjectStorage
from app.integrations.storage.s3 import S3ObjectStorage


@lru_cache
def get_object_storage() -> ObjectStorage:
    """The configured storage backend. Routes depend on this function, so tests can substitute a fake."""
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3ObjectStorage(
            bucket=settings.s3_bucket or "",
            region=settings.s3_region,
            public_base_url=settings.media_public_base_url,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id.get_secret_value() if settings.s3_access_key_id else None,
            secret_access_key=(
                settings.s3_secret_access_key.get_secret_value() if settings.s3_secret_access_key else None
            ),
        )
    return LocalObjectStorage(settings.media_local_dir, settings.media_public_base_url)


StorageDep = Annotated[ObjectStorage, Depends(get_object_storage)]
