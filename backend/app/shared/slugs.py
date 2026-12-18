import re
import secrets

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """Lowercase ASCII slug. Non-ASCII letters are dropped, so keep names transliterated in the data."""
    slug = _NON_ALNUM.sub("-", text.lower()).strip("-")
    return slug[:60] or "item"


def unique_suffix_slug(text: str) -> str:
    """Slug with a random 6-hex suffix. Used where names are not unique (e.g. restaurants)."""
    return f"{slugify(text)}-{secrets.token_hex(3)}"
