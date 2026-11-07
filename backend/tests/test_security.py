from datetime import UTC, datetime

import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password


def test_password_is_hashed():
    password = "StrongPassword123"

    hashed = hash_password(password)

    assert hashed != password


def test_correct_password_verifies():
    password = "StrongPassword123"

    hashed = hash_password(password)

    assert verify_password(password, hashed) is True


def test_incorrect_password_fails():
    password = "StrongPassword123"

    hashed = hash_password(password)

    assert verify_password("WrongPassword123", hashed) is False


def test_same_password_produces_different_hashes():
    password = "StrongPassword123"

    hash_one = hash_password(password)
    hash_two = hash_password(password)

    assert hash_one != hash_two


def test_hash_does_not_contain_plaintext_password():
    password = "StrongPassword123"

    hashed = hash_password(password)

    assert password not in hashed


def test_create_access_token():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_access_token(user_id)

    assert isinstance(token, str)

    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.algorithm],
    )

    assert payload["sub"] == user_id
    assert "exp" in payload
    assert payload["exp"] > datetime.now(UTC).timestamp()


def test_access_token_invalid_with_wrong_secret():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_access_token(user_id)

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            token,
            "wrong-secret-key-12345678901234567890",
            algorithms=[settings.algorithm],
        )
