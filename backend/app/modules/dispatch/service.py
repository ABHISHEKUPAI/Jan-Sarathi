"""Service layer for complaint submission dispatch, tracking, and 181 reminders."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.auth.models import User
from app.modules.cases.models import CaseStatus
from app.modules.complaints.models import (
    CitizenNotification,
    Complaint,
    ComplaintEvent,
    ComplaintStatus,
)
from app.modules.dispatch.adapters import (
    get_adapter_for_complaint,
    get_officer_tier,
)
from app.modules.dispatch.escalation import evaluate_escalation_candidate
from app.modules.dispatch.schemas import (
    CitizenConfirmResolvedRequest,
    CitizenNotificationItem,
    CitizenNotificationListResponse,
    DispatchReceipt,
    GrievanceTrackingResponse,
    ReminderRequest,
    ReminderResponse,
    TimelineEvent,
)
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES
from app.modules.jurisdiction.service import attach_routing_and_official


def submit_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> DispatchReceipt:
    """Officially submit an approved complaint to the government gateway."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    if (
        complaint.status == ComplaintStatus.SUBMITTED
        or complaint.external_grievance_id is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Complaint has already been submitted under Grievance ID "
                f"'{complaint.external_grievance_id}'."
            ),
        )

    if complaint.status != ComplaintStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Complaint cannot be submitted in status '{complaint.status.value}'. "
                "Only approved complaints can be officially submitted."
            ),
        )

    cat_info = PILOT_CATEGORIES.get(complaint.category or "")
    expected_days = cat_info.expected_days if cat_info else 7

    attach_routing_and_official(db, complaint)

    adapter = get_adapter_for_complaint(complaint)
    receipt = adapter.dispatch(complaint, expected_days)

    # Update database record
    prev_status = complaint.status.value
    complaint.status = ComplaintStatus.SUBMITTED
    complaint.external_grievance_id = receipt.external_grievance_id
    complaint.submitted_at = receipt.submitted_at
    complaint.expected_resolution_days = receipt.expected_resolution_days
    complaint.expected_completion_date = receipt.expected_completion_date
    complaint.assigned_officer_tier = receipt.assigned_officer_tier
    complaint.escalation_level = 0
    complaint.reminder_count = 0
    complaint.auto_escalated = False
    complaint.auto_refiled_count = 0
    unack_deadline = receipt.submitted_at + timedelta(
        hours=settings.escalation_unacknowledged_hours
    )
    complaint.next_auto_escalation_at = min(
        receipt.expected_completion_date, unack_deadline
    )
    if complaint.assigned_official_id and not complaint.assigned_at:
        complaint.assigned_at = receipt.submitted_at

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=user.id,
            actor_role=user.role.value,
            event_type="submitted",
            title="Officially Submitted",
            description=f"Transmitted to portal under ID {receipt.external_grievance_id}.",
            from_status=prev_status,
            to_status=ComplaintStatus.SUBMITTED.value,
            officer_tier=receipt.assigned_officer_tier,
            created_at=receipt.submitted_at,
        )
    )

    db.commit()
    db.refresh(complaint)

    return receipt


def track_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> GrievanceTrackingResponse:
    """Calculate and return live tracking metrics for a grievance."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    now = datetime.now(UTC)
    days_elapsed = 0
    days_remaining = 0
    is_overdue = False
    days_overdue = 0

    if complaint.submitted_at:
        days_elapsed = max(0, (now - complaint.submitted_at).days)
        is_terminal = complaint.status in (
            ComplaintStatus.RESOLVED,
            ComplaintStatus.CLOSED,
            ComplaintStatus.REJECTED,
        )
        if complaint.expected_completion_date and not is_terminal:
            is_overdue = now > complaint.expected_completion_date
            if is_overdue:
                days_overdue = max(0, (now - complaint.expected_completion_date).days)
                days_remaining = 0
            else:
                days_remaining = max(0, (complaint.expected_completion_date - now).days)

    # Build timeline events (merge pre-submission milestones + persisted ComplaintEvents)
    timeline: list[TimelineEvent] = [
        TimelineEvent(
            event_type="draft_created",
            title="Draft Created",
            description="Complaint draft initiated by citizen.",
            timestamp=complaint.created_at,
        )
    ]

    if complaint.approved_at:
        timeline.append(
            TimelineEvent(
                event_type="approved",
                title="Citizen Approved",
                description="Draft reviewed, verified and locked by citizen.",
                timestamp=complaint.approved_at,
            )
        )

    persisted_events = list(complaint.events) if hasattr(complaint, "events") else []
    has_submitted_event = any(e.event_type == "submitted" for e in persisted_events)
    has_escalated_event = any(
        e.event_type in ("escalated", "auto_escalated") for e in persisted_events
    )

    if complaint.submitted_at and complaint.external_grievance_id and not has_submitted_event:
        timeline.append(
            TimelineEvent(
                event_type="submitted",
                title="Officially Submitted",
                description=f"Transmitted to portal under ID {complaint.external_grievance_id}.",
                timestamp=complaint.submitted_at,
                officer_tier=complaint.assigned_officer_tier,
            )
        )

    for ev in persisted_events:
        timeline.append(
            TimelineEvent(
                event_type=ev.event_type,
                title=ev.title,
                description=ev.description,
                timestamp=ev.created_at,
                officer_tier=ev.officer_tier,
            )
        )

    if complaint.escalated_at and not has_escalated_event:
        timeline.append(
            TimelineEvent(
                event_type="escalated",
                title=f"Reminder #{complaint.reminder_count} Filed",
                description=f"Escalated under 181 to {complaint.assigned_officer_tier}.",
                timestamp=complaint.escalated_at,
                officer_tier=complaint.assigned_officer_tier,
            )
        )

    esc_eval = evaluate_escalation_candidate(complaint, now=now)

    return GrievanceTrackingResponse(
        complaint_id=complaint.id,
        case_id=complaint.case_id,
        external_grievance_id=complaint.external_grievance_id,
        status=complaint.status,
        category=complaint.category,
        location_address=complaint.location_address,
        location_ward=complaint.location_ward,
        authority_name=(
            complaint.authority.name if complaint.authority else None
        ),
        channel_name=(
            complaint.channel.name if complaint.channel else None
        ),
        submitted_at=complaint.submitted_at,
        expected_completion_date=complaint.expected_completion_date,
        expected_resolution_days=complaint.expected_resolution_days,
        days_elapsed=days_elapsed,
        days_remaining=days_remaining,
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        escalation_level=complaint.escalation_level,
        reminder_count=complaint.reminder_count,
        assigned_officer_tier=complaint.assigned_officer_tier,
        auto_escalated=complaint.auto_escalated,
        auto_refiled_count=complaint.auto_refiled_count,
        refiled_grievance_id=complaint.refiled_grievance_id,
        last_auto_escalation_at=complaint.last_auto_escalation_at,
        next_auto_escalation_at=complaint.next_auto_escalation_at,
        auto_escalation_eligible_now=esc_eval.eligible,
        auto_escalation_reason=esc_eval.trigger_reason,
        timeline=timeline,
    )


def remind_and_escalate_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
    payload: ReminderRequest,
) -> ReminderResponse:
    """File an official 181 reminder and escalate complaint to the next appellate tier."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    if complaint.status not in (
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.ACKNOWLEDGED,
        ComplaintStatus.IN_PROGRESS,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only officially submitted unresolved grievances can receive a reminder or escalation.",
        )

    previous_tier = (
        complaint.assigned_officer_tier
        or get_officer_tier(complaint.category, complaint.escalation_level)
    )

    complaint.reminder_count += 1
    complaint.escalation_level = min(2, complaint.escalation_level + 1)
    new_tier = get_officer_tier(complaint.category, complaint.escalation_level)
    complaint.assigned_officer_tier = new_tier

    now = datetime.now(UTC)
    complaint.escalated_at = now
    complaint.next_auto_escalation_at = (
        now + timedelta(hours=settings.escalation_tier2_cooldown_hours)
        if complaint.escalation_level < 2
        else None
    )

    reason_text = f" Reason: '{payload.reason}'." if payload.reason else ""

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=user.id,
            actor_role=user.role.value,
            event_type="escalated",
            title=f"Reminder #{complaint.reminder_count} Filed",
            description=f"Escalated under 181 to {new_tier}.{reason_text}",
            from_status=complaint.status.value,
            to_status=complaint.status.value,
            officer_tier=new_tier,
            created_at=now,
        )
    )

    db.commit()
    db.refresh(complaint)

    return ReminderResponse(
        complaint_id=complaint.id,
        external_grievance_id=complaint.external_grievance_id or "",
        reminder_count=complaint.reminder_count,
        escalation_level=complaint.escalation_level,
        escalated_at=now,
        previous_officer_tier=previous_tier,
        new_officer_tier=new_tier,
        acknowledgement_message=(
            f"Formal Reminder #{complaint.reminder_count} successfully lodged under Rajasthan Sampark Chapter 5.{reason_text} "
            f"Grievance ID {complaint.external_grievance_id} has been escalated from {previous_tier} to {new_tier}."
        ),
    )


def confirm_complaint_resolved(
    db: Session,
    user: User,
    complaint_id: UUID,
    payload: CitizenConfirmResolvedRequest,
) -> GrievanceTrackingResponse:
    """Allow the citizen to confirm an active grievance has been sorted/resolved."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    if complaint.status not in (
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.ACKNOWLEDGED,
        ComplaintStatus.IN_PROGRESS,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only active submitted grievances can be confirmed as resolved.",
        )

    prev_status = complaint.status.value
    now = datetime.now(UTC)
    complaint.status = ComplaintStatus.RESOLVED
    complaint.resolved_at = now
    complaint.last_official_action_at = now
    complaint.next_auto_escalation_at = None

    if complaint.case is not None:
        complaint.case.status = CaseStatus.COMPLETED

    note_suffix = f" Citizen note: '{payload.note}'." if payload.note else ""
    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=user.id,
            actor_role=user.role.value,
            event_type="citizen_confirmed_resolved",
            title="Issue Confirmed Sorted by Citizen",
            description=f"Citizen confirmed that the grievance has been resolved.{note_suffix}",
            from_status=prev_status,
            to_status=ComplaintStatus.RESOLVED.value,
            officer_tier=complaint.assigned_officer_tier,
            created_at=now,
        )
    )

    db.commit()
    return track_complaint(db=db, user=user, complaint_id=complaint_id)


def list_citizen_notifications(
    db: Session,
    user: User,
    unread_only: bool = False,
    limit: int = 30,
) -> CitizenNotificationListResponse:
    """List automated escalation & lifecycle alerts belonging to the authenticated citizen."""
    unread_count = db.scalar(
        select(func.count(CitizenNotification.id)).where(
            CitizenNotification.user_id == user.id,
            CitizenNotification.is_read.is_(False),
        )
    ) or 0

    stmt = (
        select(CitizenNotification)
        .where(CitizenNotification.user_id == user.id)
        .order_by(CitizenNotification.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        stmt = stmt.where(CitizenNotification.is_read.is_(False))

    items = list(db.scalars(stmt).all())
    return CitizenNotificationListResponse(
        unread_count=int(unread_count),
        items=[CitizenNotificationItem.model_validate(item) for item in items],
    )


def mark_notification_read(
    db: Session,
    user: User,
    notification_id: UUID,
) -> CitizenNotificationItem:
    """Mark a single citizen notification as read."""
    notif = db.get(CitizenNotification, notification_id)
    if notif is None or notif.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(notif)

    return CitizenNotificationItem.model_validate(notif)


def mark_all_notifications_read(db: Session, user: User) -> int:
    """Mark all unread notifications for the citizen as read and return count updated."""
    unread = list(
        db.scalars(
            select(CitizenNotification).where(
                CitizenNotification.user_id == user.id,
                CitizenNotification.is_read.is_(False),
            )
        ).all()
    )
    now = datetime.now(UTC)
    for notif in unread:
        notif.is_read = True
        notif.read_at = now

    if unread:
        db.commit()
    return len(unread)
