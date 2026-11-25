"""API router for government official login, area priority queues, and accountability."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.modules.auth.models import User, UserRole
from app.modules.auth.schemas import TokenResponse, UserLogin

router = APIRouter(
    prefix="/admin",
    tags=["Government Official & Authority Console"],
)


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate a government official or main authority administrator",
)
def login_official(
    payload: UserLogin,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an official/authority user and reject citizen accounts."""
    email = str(payload.email).lower()
    user = db.scalar(select(User).where(User.email == email))

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive official account",
        )

    if user.role not in (UserRole.OFFICIAL, UserRole.AUTHORITY_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Government official credentials required. Citizens must use the citizen portal.",
        )

    access_token = create_access_token(
        str(user.id),
        role=user.role.value,
    )
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
    )
