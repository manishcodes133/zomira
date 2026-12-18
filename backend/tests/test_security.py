import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.security import (
    ACCESS_TOKEN_TYPE,
    JWT_ALGORITHM,
    JWT_ISSUER,
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.core.config import get_settings
from app.shared.time import utc_now


def test_password_hash_round_trip() -> None:
    password_hash = hash_password("correct-horse-battery")

    assert password_hash.startswith("$argon2id$")
    assert verify_password(password_hash, "correct-horse-battery") is True
    assert verify_password(password_hash, "wrong-password-here") is False


def test_verify_password_rejects_malformed_hash() -> None:
    assert verify_password("not-a-real-hash", "anything") is False


def test_access_token_round_trip_returns_user_id() -> None:
    user_id = uuid.uuid4()
    token, ttl = create_access_token(user_id)

    assert decode_access_token(token) == user_id
    assert ttl == get_settings().access_token_ttl_minutes * 60


def test_expired_access_token_is_rejected() -> None:
    settings = get_settings()
    past = utc_now() - timedelta(minutes=5)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": ACCESS_TOKEN_TYPE,
            "iss": JWT_ISSUER,
            "iat": past - timedelta(minutes=15),
            "exp": past,
        },
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_token_signed_with_other_key_is_rejected() -> None:
    forged = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": ACCESS_TOKEN_TYPE,
            "iss": JWT_ISSUER,
            "iat": utc_now(),
            "exp": utc_now() + timedelta(minutes=5),
        },
        "an-attacker-chosen-key-that-is-long-enough-1234",
        algorithm=JWT_ALGORITHM,
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(forged)


def test_token_of_wrong_type_is_rejected() -> None:
    settings = get_settings()
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": "refresh",
            "iss": JWT_ISSUER,
            "iat": utc_now(),
            "exp": utc_now() + timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_opaque_tokens_are_unique_and_hash_deterministically() -> None:
    first, second = generate_opaque_token(), generate_opaque_token()

    assert first != second
    assert len(first) >= 60
    assert hash_opaque_token(first) == hash_opaque_token(first)
    assert hash_opaque_token(first) != first
    assert len(hash_opaque_token(first)) == 64
