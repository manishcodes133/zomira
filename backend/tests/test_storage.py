import asyncio

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import NotFoundError, ServiceUnavailableError
from app.integrations.storage.local import LocalObjectStorage
from app.integrations.storage.s3 import S3ObjectStorage
from app.shared.images import detect_image

BUCKET = "zomira-test-media"
REGION = "ap-south-1"


@pytest.fixture
def aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # Fake credentials so nothing can reach a real AWS account, even by accident.
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)


def make_storage() -> S3ObjectStorage:
    return S3ObjectStorage(bucket=BUCKET, region=REGION, public_base_url="https://cdn.example.com/media")


def test_s3_put_and_delete_round_trip(aws_env: None) -> None:
    with mock_aws():
        boto3.client("s3", region_name=REGION).create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        storage = make_storage()

        asyncio.run(storage.put("menu/a/b/c.png", b"\x89PNG-bytes", "image/png"))
        obj = boto3.client("s3", region_name=REGION).get_object(Bucket=BUCKET, Key="menu/a/b/c.png")
        assert obj["Body"].read() == b"\x89PNG-bytes"
        assert obj["ContentType"] == "image/png"
        assert "immutable" in obj["CacheControl"]

        asyncio.run(storage.delete("menu/a/b/c.png"))
        with pytest.raises(ClientError) as gone:  # the object is gone
            boto3.client("s3", region_name=REGION).get_object(Bucket=BUCKET, Key="menu/a/b/c.png")
        assert gone.value.response["Error"]["Code"] == "NoSuchKey"


def test_s3_public_url_uses_the_configured_base() -> None:
    assert make_storage().public_url("menu/x.jpg") == "https://cdn.example.com/media/menu/x.jpg"


def test_s3_failure_is_a_generic_503(aws_env: None) -> None:
    with mock_aws():
        # The bucket does not exist, so the provider call fails. Clients get a generic message only.
        storage = make_storage()
        with pytest.raises(ServiceUnavailableError) as raised:
            asyncio.run(storage.put("menu/x.png", b"data", "image/png"))
        assert raised.value.code == "service_unavailable"
        assert "NoSuchBucket" not in raised.value.message


def test_s3_backend_requires_a_bucket() -> None:
    with pytest.raises(ValidationError, match="S3_BUCKET"):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://u:p@localhost/db",
            jwt_secret_key="x" * 40,
            storage_backend="s3",
        )


def test_local_storage_writes_inside_its_root(tmp_path) -> None:  # type: ignore[no-untyped-def]
    storage = LocalObjectStorage(str(tmp_path / "media"), "/api/media")
    asyncio.run(storage.put("menu/a.png", b"png", "image/png"))
    assert (tmp_path / "media" / "menu" / "a.png").read_bytes() == b"png"
    assert storage.public_url("menu/a.png") == "/api/media/menu/a.png"


def test_local_storage_refuses_keys_outside_its_root(tmp_path) -> None:  # type: ignore[no-untyped-def]
    storage = LocalObjectStorage(str(tmp_path / "media"), "/api/media")
    for escape in ("../secret.txt", "menu/../../secret.txt", "/etc/passwd"):
        with pytest.raises(NotFoundError):
            storage.file_path(escape)


@pytest.mark.parametrize(
    ("data", "extension", "content_type"),
    [
        (b"\xff\xd8\xff\xe0rest", "jpg", "image/jpeg"),
        (b"\x89PNG\r\n\x1a\nrest", "png", "image/png"),
        (b"RIFF\x10\x00\x00\x00WEBPVP8 rest", "webp", "image/webp"),
    ],
)
def test_detects_supported_images(data: bytes, extension: str, content_type: str) -> None:
    detected = detect_image(data)
    assert detected is not None
    assert (detected.extension, detected.content_type) == (extension, content_type)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"<html>hi</html>",
        b"GIF89a" + b"\x00" * 10,
        b"RIFF\x10\x00\x00\x00WAVEfmt ",  # a RIFF container that is not WebP
    ],
)
def test_rejects_everything_else(data: bytes) -> None:
    assert detect_image(data) is None
