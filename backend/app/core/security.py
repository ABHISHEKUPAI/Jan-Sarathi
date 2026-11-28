from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings


def create_access_token(user_id: str, role: str | None = None) -> str:
    expire = datetime.now(UTC) + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    payload: dict[str, object] = {
        "sub": user_id,
        "exp": expire,
    }
    if role is not None:
        payload["role"] = role

    return jwt.encode(
        payload,
        settings.secret_key,
        algorithm=settings.algorithm,
    )

# Create a password hashing instance using recommended settings.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Convert a plaintext password into a secure hash."""
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Check whether a plaintext password matches its stored hash."""
    return password_hash.verify(plain_password, hashed_password)