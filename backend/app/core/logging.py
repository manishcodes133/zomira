import logging

from app.core.config import get_settings


def configure_logging() -> None:
    """Configures root logging once. Structured JSON logging is added in Phase 12."""
    level = get_settings().log_level
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
