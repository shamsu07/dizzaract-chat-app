from datetime import timedelta

import pytest

from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    get_access_token_subject,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hash_verification() -> None:
    password_hash = hash_password("correct-horse-battery-staple")

    assert password_hash != "correct-horse-battery-staple"
    assert verify_password("correct-horse-battery-staple", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_refresh_token_generation_and_hashing() -> None:
    token = generate_refresh_token()
    token_hash = hash_refresh_token(token)

    assert token
    assert token_hash != token
    assert hash_refresh_token(token) == token_hash


def test_access_token_subject_round_trip() -> None:
    token = create_access_token("user-id-123")

    assert get_access_token_subject(token) == "user-id-123"


def test_expired_access_token_is_rejected() -> None:
    token = create_access_token("user-id-123", expires_delta=timedelta(seconds=-1))

    with pytest.raises(TokenError):
        decode_access_token(token)
