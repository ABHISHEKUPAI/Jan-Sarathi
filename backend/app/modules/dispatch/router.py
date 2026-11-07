"""Router for complaint dispatch, live tracking, and 181 reminders."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.dispatch import service
from app.modules.dispatch.schemas import (
    DispatchReceipt,
    GrievanceTrackingResponse,
    ReminderRequest,
    ReminderResponse,
)

router = APIRouter(prefix="/complaints", tags=["Dispatch & Tracking"])


@router.post(
    "/{complaint_id}/submit",
    response_model=DispatchReceipt,
    status_code=status.HTTP_200_OK,
    summary="Officially submit an approved complaint to the government gateway",
)
def submit_complaint(
    complaint_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DispatchReceipt:
    """Submit an approved complaint to the designated government portal (Jaipur Samadhan / Sampark).

    - Generates an authentic 15-digit Grievance Registration Number.
    - Stamps the submission timestamp, expected SLA deadline, and initial assigned officer tier.
    - Transitions complaint status to `submitted`.
    """
    return service.submit_complaint(
        db=db,
        user=current_user,
        complaint_id=complaint_id,
    )


@router.get(
    "/{complaint_id}/track",
    response_model=GrievanceTrackingResponse,
    summary="Track the live resolution status, SLA timeline, and officer tier of a grievance",
)
def track_complaint(
    complaint_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GrievanceTrackingResponse:
    """Return live tracking metrics, lifecycle timeline, days elapsed, and overdue status."""
    return service.track_complaint(
        db=db,
        user=current_user,
        complaint_id=complaint_id,
    )


@router.post(
    "/{complaint_id}/remind",
    response_model=ReminderResponse,
    summary="Lodge an official 181 Reminder and escalate an unresolved grievance",
)
def remind_complaint(
    complaint_id: UUID,
    payload: ReminderRequest = ReminderRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    """Lodge an official 181 Reminder (अनुस्मारक) for an unresolved grievance.

    - Increments the complaint reminder count.
    - Escalates the case from Junior Engineer to Executive Engineer / First Appellate Authority.
    - Records an audit trail in the grievance lifecycle timeline.
    """
    return service.remind_and_escalate_complaint(
        db=db,
        user=current_user,
        complaint_id=complaint_id,
        payload=payload,
    )
