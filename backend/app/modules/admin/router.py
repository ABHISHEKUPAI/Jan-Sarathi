"""API router for government official login, area priority queues, and accountability."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminComplaintDetailResponse,
    AdminComplaintQueueResponse,
    AdminPriorityOverrideRequest,
    AdminReassignRequest,
    AdminStatusUpdateRequest,
    AreaPriorityOverviewResponse,
)
from app.modules.auth.dependencies import require_authority_admin, require_official
from app.modules.auth.models import User, UserRole
from app.modules.auth.schemas import TokenResponse, UserLogin
from app.modules.complaints.models import ComplaintStatus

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


@router.get(
    "/areas/priority",
    response_model=AreaPriorityOverviewResponse,
    summary="Get respective areas ranked by complaint priority, breaches, and repeat inaction",
)
def get_areas_priority_overview(
    group_by: Literal["ward", "zone"] = Query(default="ward"),
    authority_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    top_issues_per_area: int = Query(default=3, ge=1, le=10),
    current_official: User = Depends(require_official),
    db: Session = Depends(get_db),
) -> AreaPriorityOverviewResponse:
    """Aggregate open grievances per ward or zone in priority order."""
    return service.get_area_priority_overview(
        db=db,
        actor=current_official,
        group_by=group_by,
        authority_id=authority_id,
        category=category,
        top_issues_per_area=top_issues_per_area,
    )


@router.get(
    "/complaints",
    response_model=AdminComplaintQueueResponse,
    summary="List scoped grievances sorted in deterministic priority order",
)
def list_priority_complaints(
    zone_id: UUID | None = Query(default=None),
    ward_id: UUID | None = Query(default=None),
    area_key: str | None = Query(default=None),
    authority_id: UUID | None = Query(default=None),
    assigned_official_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    active_only: bool = Query(default=True),
    priority_band: str | None = Query(default=None),
    only_overdue: bool = Query(default=False),
    only_escalated: bool = Query(default=False),
    only_unacknowledged: bool = Query(default=False),
    only_repeated: bool = Query(default=False),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_official: User = Depends(require_official),
    db: Session = Depends(get_db),
) -> AdminComplaintQueueResponse:
    """Return paginated priority-ranked complaints within the official's scope."""
    return service.list_admin_complaints(
        db=db,
        actor=current_official,
        zone_id=zone_id,
        ward_id=ward_id,
        area_key=area_key,
        authority_id=authority_id,
        assigned_official_id=assigned_official_id,
        category=category,
        status_filter=status_filter,
        active_only=active_only,
        priority_band=priority_band,
        only_overdue=only_overdue,
        only_escalated=only_escalated,
        only_unacknowledged=only_unacknowledged,
        only_repeated=only_repeated,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/complaints/{complaint_id}",
    response_model=AdminComplaintDetailResponse,
    summary="Inspect full grievance petition, priority factors, evidence, and audit timeline",
)
def get_admin_complaint_detail(
    complaint_id: UUID,
    current_official: User = Depends(require_official),
    db: Session = Depends(get_db),
) -> AdminComplaintDetailResponse:
    """Return detailed official view of a submitted complaint."""
    return service.get_admin_complaint_detail(
        db=db,
        actor=current_official,
        complaint_id=complaint_id,
    )


@router.patch(
    "/complaints/{complaint_id}/status",
    response_model=AdminComplaintDetailResponse,
    summary="Update grievance operational status (acknowledge, in_progress, resolved, rejected)",
)
def update_complaint_status(
    complaint_id: UUID,
    payload: AdminStatusUpdateRequest,
    current_official: User = Depends(require_official),
    db: Session = Depends(get_db),
) -> AdminComplaintDetailResponse:
    """Record official progress or resolution on a scoped grievance."""
    return service.update_complaint_status(
        db=db,
        actor=current_official,
        complaint_id=complaint_id,
        payload=payload,
    )


@router.post(
    "/complaints/{complaint_id}/reassign",
    response_model=AdminComplaintDetailResponse,
    summary="Reassign grievance to another official, department wing, or officer tier",
)
def reassign_complaint(
    complaint_id: UUID,
    payload: AdminReassignRequest,
    current_admin: User = Depends(require_authority_admin),
    db: Session = Depends(get_db),
) -> AdminComplaintDetailResponse:
    """Reassign stalled or misrouted complaints under main authority oversight."""
    return service.reassign_complaint(
        db=db,
        actor=current_admin,
        complaint_id=complaint_id,
        payload=payload,
    )


@router.patch(
    "/complaints/{complaint_id}/priority",
    response_model=AdminComplaintDetailResponse,
    summary="Override or reset priority score for an urgent grievance",
)
def override_complaint_priority(
    complaint_id: UUID,
    payload: AdminPriorityOverrideRequest,
    current_admin: User = Depends(require_authority_admin),
    db: Session = Depends(get_db),
) -> AdminComplaintDetailResponse:
    """Allow the main authority to manually prioritize or clear priority overrides."""
    return service.override_complaint_priority(
        db=db,
        actor=current_admin,
        complaint_id=complaint_id,
        payload=payload,
    )
