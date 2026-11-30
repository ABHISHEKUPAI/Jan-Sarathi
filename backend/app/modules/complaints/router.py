from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user, get_optional_current_user
from app.modules.auth.models import User
from app.modules.complaints.schemas import (
    ComplaintApprove,
    ComplaintCreate,
    ComplaintResponse,
    ComplaintUpdate,
    SharedComplaintResponse,
    ShareLinkResponse,
    UpvoteToggleResponse,
)
from app.modules.complaints.service import (
    approve_complaint,
    create_complaint,
    ensure_share_token,
    get_complaint,
    get_complaints,
    get_shared_complaint,
    toggle_complaint_upvote,
    update_complaint,
)
from app.modules.jurisdiction.service import resolve_and_attach_to_complaint

router = APIRouter(
    prefix="/complaints",
    tags=["Complaints"],
)


@router.post(
    "",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_complaint_endpoint(
    payload: ComplaintCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new complaint draft linked to an authenticated citizen's case."""
    return create_complaint(db, current_user, payload)


@router.get(
    "",
    response_model=list[ComplaintResponse],
)
def get_complaints_endpoint(
    case_id: UUID | None = Query(default=None, description="Filter by case ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all complaints belonging to the authenticated citizen."""
    return get_complaints(db, current_user, case_id=case_id)


@router.get(
    "/shared/{share_token}",
    response_model=SharedComplaintResponse,
)
def get_shared_complaint_endpoint(
    share_token: str,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    """Retrieve sanitized public details for a shared complaint."""
    return get_shared_complaint(db, share_token, current_user=current_user)


@router.post(
    "/{complaint_id}/share",
    response_model=ShareLinkResponse,
)
def share_complaint_endpoint(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate or fetch a shareable token for an owned submitted complaint."""
    return ensure_share_token(db, current_user, complaint_id)


@router.post(
    "/{complaint_id}/upvote",
    response_model=UpvoteToggleResponse,
)
def toggle_upvote_endpoint(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Toggle the authenticated citizen's upvote on another user's submitted complaint."""
    return toggle_complaint_upvote(db, current_user, complaint_id)


@router.get(
    "/{complaint_id}",
    response_model=ComplaintResponse,
)
def get_complaint_endpoint(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve details for a specific complaint (owner-only)."""
    return get_complaint(db, current_user, complaint_id)


@router.patch(
    "/{complaint_id}",
    response_model=ComplaintResponse,
)
def update_complaint_endpoint(
    complaint_id: UUID,
    payload: ComplaintUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update fields on a draft complaint before citizen approval."""
    return update_complaint(db, current_user, complaint_id, payload)


@router.post(
    "/{complaint_id}/approve",
    response_model=ComplaintResponse,
)
def approve_complaint_endpoint(
    complaint_id: UUID,
    payload: ComplaintApprove | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record explicit citizen sign-off on the complaint draft."""
    return approve_complaint(db, current_user, complaint_id, payload)


@router.post(
    "/{complaint_id}/resolve-authority",
    response_model=ComplaintResponse,
)
def resolve_complaint_authority_endpoint(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deterministically resolve and attach the responsible authority to the citizen's complaint."""
    return resolve_and_attach_to_complaint(db, current_user, complaint_id)
