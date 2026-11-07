import pytest
from pydantic import ValidationError

from app.modules.auth.schemas import UserCreate


def test_valid_user_creation():
    user = UserCreate(
        full_name="Abhishek Pai",
        email="abhishek@example.com",
        password="StrongPassword123",
    )

    assert user.full_name == "Abhishek Pai"
    assert user.email == "abhishek@example.com"


def test_invalid_email():
    with pytest.raises(ValidationError):
        UserCreate(
            full_name="Abhishek Pai",
            email="invalid-email",
            password="StrongPassword123",
        )


def test_short_password():
    with pytest.raises(ValidationError):
        UserCreate(
            full_name="Abhishek Pai",
            email="abhishek@example.com",
            password="short",
        )


def test_empty_name():
    with pytest.raises(ValidationError):
        UserCreate(
            full_name="",
            email="abhishek@example.com",
            password="StrongPassword123",
        )


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        UserCreate(
            full_name="Abhishek Pai",
            email="abhishek@example.com",
            password="StrongPassword123",
            is_admin=True,
        )