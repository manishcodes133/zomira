from dataclasses import dataclass

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


@dataclass(frozen=True)
class DetectedImage:
    extension: str
    content_type: str


def detect_image(data: bytes) -> DetectedImage | None:
    """Identifies JPEG, PNG or WebP from the file's leading bytes.

    The client's Content-Type header is ignored: it is trivially forged. Anything else (SVG, HTML, GIF,
    archives) returns None and is rejected.
    """
    if data[:3] == b"\xff\xd8\xff":
        return DetectedImage("jpg", "image/jpeg")
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return DetectedImage("png", "image/png")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return DetectedImage("webp", "image/webp")
    return None
