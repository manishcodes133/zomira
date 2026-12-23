import json
import logging
import sys
from datetime import UTC, datetime

from app.core.config import get_settings
from app.core.middleware import request_id_var


class JsonFormatter(logging.Formatter):
    """One JSON object per line: time, level, logger, message, request_id and exception when present."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = request_id_var.get()
        if request_id:
            payload["request_id"] = request_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    """Configures root logging once. Production uses JSON lines (LOG_FORMAT=json); local runs use plain text."""
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    if settings.log_format == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] [%(request_id)s] %(message)s")
        )
        handler.addFilter(_RequestIdFilter())
    logging.basicConfig(level=settings.log_level, handlers=[handler], force=True)

    # Uvicorn installs its own handlers before the app loads. Route its records through the same handler,
    # so access logs are also JSON and carry the request id.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True


class _RequestIdFilter(logging.Filter):
    """Adds request_id to text records so the text format can show it."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"
        return True
