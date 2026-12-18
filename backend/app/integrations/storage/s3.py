import asyncio
import logging

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


class S3ObjectStorage:
    """S3-compatible object storage. boto3 is synchronous, so calls run in a worker thread."""

    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        public_base_url: str,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
    ) -> None:
        self._bucket = bucket
        self._public_base_url = public_base_url.rstrip("/")
        # With no explicit keys, boto3 uses its default chain (for example an EC2 instance role).
        self._client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
        )

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        def upload() -> None:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )

        await self._call(upload, "upload")

    async def delete(self, key: str) -> None:
        await self._call(lambda: self._client.delete_object(Bucket=self._bucket, Key=key), "delete")

    def public_url(self, key: str) -> str:
        return f"{self._public_base_url}/{key}"

    async def _call(self, operation, action: str) -> None:  # type: ignore[no-untyped-def]
        try:
            await asyncio.to_thread(operation)
        except (BotoCoreError, ClientError) as exc:
            # Log the provider error server-side only; clients get a generic message.
            logger.error("Object storage %s failed: %s", action, exc)
            raise ServiceUnavailableError("Image storage is unavailable. Please try again.") from exc
