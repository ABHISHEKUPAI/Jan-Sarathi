import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import verify_password
from app.modules.auth.models import User


def test_register_user(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Abhishek Pai",
            "email": "abhishek@example.com",
            "password": "StrongPassword123",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["full_name"] == "Abhishek Pai"
    assert data["email"] == "abhishek@example.com"
    assert data["is_active"] is True

    assert "password" not in data
    assert "hashed_password" not in data


def test_register_duplicate_email(client):
    payload = {
        "full_name": "Abhishek Pai",
        "email": "abhishek@example.com",
        "password": "StrongPassword123",
    }

    first_response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    second_response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_register_invalid_email(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Abhishek Pai",
            "email": "invalid-email",
            "password": "StrongPassword123",
        },
    )

    assert response.status_code == 422


def test_register_short_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Abhishek Pai",
            "email": "abhishek@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_register_password_is_hashed(client, test_engine):
    payload = {
        "full_name": "Abhishek Pai",
        "email": "abhishek@example.com",
        "password": "StrongPassword123",
    }

    response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert response.status_code == 201

    with Session(test_engine) as db:
        user = db.scalar(
            select(User).where(User.email == "abhishek@example.com")
        )
        assert user is not None
        assert user.hashed_password != "StrongPassword123"
        assert verify_password("StrongPassword123", user.hashed_password) is True


def test_login_user(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": "login@example.com",
            "password": "securepassword123",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@example.com",
            "password": "securepassword123",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": "login@example.com",
            "password": "securepassword123",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@example.com",
            "password": "wrongpassword123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_nonexistent_user(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "securepassword123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_invalid_email(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "invalid-email",
            "password": "securepassword123",
        },
    )

    assert response.status_code == 422


def test_get_current_user(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": "me@example.com",
            "password": "securepassword123",
        },
    )

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "me@example.com",
            "password": "securepassword123",
        },
    )

    token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"
    assert response.json()["full_name"] == "Test User"
    assert "hashed_password" not in response.json()


def test_get_current_user_without_token(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_get_current_user_with_invalid_token(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid.token.value",
        },
    )

    assert response.status_code == 401


def test_login_inactive_user(client, test_engine):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Inactive User",
            "email": "inactive@example.com",
            "password": "securepassword123",
        },
    )

    with Session(test_engine) as db:
        user = db.scalar(
            select(User).where(User.email == "inactive@example.com")
        )
        assert user is not None
        user.is_active = False
        db.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "inactive@example.com",
            "password": "securepassword123",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user"


def test_get_current_user_inactive_user(client, test_engine):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Inactive User 2",
            "email": "inactive2@example.com",
            "password": "securepassword123",
        },
    )

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "inactive2@example.com",
            "password": "securepassword123",
        },
    )
    token = login_response.json()["access_token"]

    with Session(test_engine) as db:
        user = db.scalar(
            select(User).where(User.email == "inactive2@example.com")
        )
        assert user is not None
        user.is_active = False
        db.commit()

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user"


def test_get_current_user_expired_token(client):
    past = datetime.now(UTC) - timedelta(minutes=10)
    expired_token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": past},
        settings.secret_key,
        algorithm=settings.algorithm,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


def test_get_current_user_invalid_sub_format(client):
    token = jwt.encode(
        {"sub": "not-a-uuid", "exp": datetime.now(UTC) + timedelta(minutes=15)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token payload"


def test_get_current_user_missing_sub(client):
    token = jwt.encode(
        {"exp": datetime.now(UTC) + timedelta(minutes=15)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token payload"


def test_get_current_user_user_not_found(client):
    nonexistent_user_id = str(uuid.uuid4())
    token = jwt.encode(
        {"sub": nonexistent_user_id, "exp": datetime.now(UTC) + timedelta(minutes=15)},
        settings.secret_key,
        algorithm=settings.algorithm,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "User not found"

    