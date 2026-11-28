"""Automated SLA Breach Monitoring, Tiered Escalation & Rajasthan Sampark 181 Auto-Refiling Engine."""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.modules.admin.priority import ACTIVE_QUEUE_STATUSES, _as_utc
from app.modules.cases.models import Message
from app.modules.complaints.models import (
    CitizenNotification,
    Complaint,
    ComplaintEvent,
    NoticeStatus,
    NoticeType,
    OfficialAccountabilityNotice,
)
from app.modules.dispatch.adapters import RajasthanSamparkAdapter, get_officer_tier

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EscalationPolicy:
    """Deterministic thresholds governing automated escalation and refiling."""

    unacknowledged_hours: float = 24.0
    tier2_cooldown_hours: float = 24.0
    stale_in_progress_hours: float = 48.0
    auto_issue_notice_at_tier2: bool = True

    @classmethod
    def from_settings(cls) -> "EscalationPolicy":
        return cls(
            unacknowledged_hours=settings.escalation_unacknowledged_hours,
            tier2_cooldown_hours=settings.escalation_tier2_cooldown_hours,
        )


@dataclass(frozen=True)
class EscalationCandidate:
    """Assessment of whether an active grievance requires automated escalation."""

    eligible: bool
    target_level: int
    trigger_code: str | None
    trigger_reason: str | None


@dataclass
class AutoEscalationActionItem:
    """Outcome record for a single escalated & auto-refiled complaint."""

    complaint_id: UUID
    external_grievance_id: str | None
    refiled_grievance_id: str | None
    previous_level: int
    new_level: int
    previous_officer_tier: str
    new_officer_tier: str
    trigger_code: str
    trigger_reason: str
    accountability_notice_issued: bool = False


@dataclass
class AutoEscalationSweepResult:
    """Summary returned after a scheduled or manual auto-escalation sweep."""

    ran_at: datetime
    dry_run: bool
    scanned_count: int
    eligible_count: int
    escalated_count: int
    accountability_notices_issued: int
    actions: list[AutoEscalationActionItem] = field(default_factory=list)


def evaluate_escalation_candidate(
    complaint: Complaint,
    now: datetime | None = None,
    policy: EscalationPolicy | None = None,
) -> EscalationCandidate:
    """Deterministically evaluate if a complaint qualifies for automated escalation & refiling."""
    pol = policy or EscalationPolicy.from_settings()
    now_utc = _as_utc(now) or datetime.now(UTC)

    if complaint.status not in ACTIVE_QUEUE_STATUSES:
        return EscalationCandidate(False, complaint.escalation_level, None, None)

    submitted_at = _as_utc(complaint.submitted_at)
    if submitted_at is None:
        return EscalationCandidate(False, complaint.escalation_level, None, None)

    if complaint.escalation_level >= 2:
        return EscalationCandidate(False, 2, None, None)

    expected_completion = _as_utc(complaint.expected_completion_date)
    acknowledged_at = _as_utc(complaint.acknowledged_at)
    last_action_at = _as_utc(complaint.last_official_action_at) or acknowledged_at

    is_sla_breached = bool(expected_completion and now_utc > expected_completion)
    hours_since_submission = max(0.0, (now_utc - submitted_at).total_seconds() / 3600.0)
    hours_since_last_action = (
        max(0.0, (now_utc - last_action_at).total_seconds() / 3600.0)
        if last_action_at
        else hours_since_submission
    )

    if complaint.escalation_level == 0:
        if is_sla_breached and acknowledged_at is None:
            return EscalationCandidate(
                eligible=True,
                target_level=1,
                trigger_code="sla_breached_unacknowledged",
                trigger_reason="Official SLA deadline expired with zero official acknowledgement",
            )
        if is_sla_breached:
            return EscalationCandidate(
                eligible=True,
                target_level=1,
                trigger_code="sla_breached",
                trigger_reason="Official SLA resolution deadline exceeded without closure",
            )
        if acknowledged_at is None and hours_since_submission >= pol.unacknowledged_hours:
            return EscalationCandidate(
                eligible=True,
                target_level=1,
                trigger_code="unacknowledged_inaction",
                trigger_reason=(
                    f"No official acknowledgement or action within {int(pol.unacknowledged_hours)}h of submission"
                ),
            )
        return EscalationCandidate(False, 0, None, None)

    # Tier 1 -> Tier 2 evaluation: respect cooldown window from last escalation
    last_esc = (
        _as_utc(complaint.last_auto_escalation_at)
        or _as_utc(complaint.escalated_at)
        or submitted_at
    )
    cooldown_deadline = (
        _as_utc(complaint.next_auto_escalation_at)
        or (last_esc + timedelta(hours=pol.tier2_cooldown_hours))
    )
    if now_utc < cooldown_deadline:
        return EscalationCandidate(False, 1, None, None)

    # Check if official took meaningful action AFTER the Tier 1 escalation
    official_acted_since_esc = bool(last_action_at and last_action_at > last_esc)
    if official_acted_since_esc and not is_sla_breached and hours_since_last_action < pol.stale_in_progress_hours:
        return EscalationCandidate(False, 1, None, None)

    if is_sla_breached:
        return EscalationCandidate(
            eligible=True,
            target_level=2,
            trigger_code="appellate_sla_breach",
            trigger_reason=(
                "No resolution from First Appellate Authority after SLA expiry & appellate waiting window"
            ),
        )

    if acknowledged_at is None or hours_since_last_action >= pol.stale_in_progress_hours or not official_acted_since_esc:
        return EscalationCandidate(
            eligible=True,
            target_level=2,
            trigger_code="appellate_inaction",
            trigger_reason="Continued official inaction beyond First Appellate Authority response window",
        )

    return EscalationCandidate(False, 1, None, None)


def _generate_unique_refiled_id(
    db: Session,
    adapter: RajasthanSamparkAdapter,
    complaint: Complaint,
    new_level: int,
    new_tier: str,
    trigger_reason: str,
) -> tuple[str, str]:
    """Generate a unique Rajasthan Sampark 181 refiling docket ID."""
    for _ in range(5):
        refiled_id, ack = adapter.refile_escalation(
            complaint=complaint,
            new_level=new_level,
            new_officer_tier=new_tier,
            trigger_reason=trigger_reason,
        )
        exists = db.scalar(
            select(Complaint.id).where(Complaint.refiled_grievance_id == refiled_id)
        )
        if exists is None:
            return refiled_id, ack
    return adapter.refile_escalation(
        complaint=complaint,
        new_level=new_level,
        new_officer_tier=new_tier,
        trigger_reason=trigger_reason,
    )


def _maybe_issue_tier2_accountability_notice(
    db: Session,
    complaint: Complaint,
    trigger_reason: str,
    refiled_id: str,
    now_utc: datetime,
) -> bool:
    """Issue an automatic supervisory ESCALATION_DIRECTIVE notice at Tier 2 if official assigned."""
    if complaint.assigned_official_id is None:
        return False

    existing_open = db.scalar(
        select(OfficialAccountabilityNotice.id).where(
            OfficialAccountabilityNotice.official_id == complaint.assigned_official_id,
            OfficialAccountabilityNotice.complaint_id == complaint.id,
            OfficialAccountabilityNotice.notice_type == NoticeType.ESCALATION_DIRECTIVE,
            OfficialAccountabilityNotice.status == NoticeStatus.OPEN,
        )
    )
    if existing_open is not None:
        return False

    orig_id = complaint.external_grievance_id or str(complaint.id)[:8].upper()
    notice = OfficialAccountabilityNotice(
        official_id=complaint.assigned_official_id,
        issued_by_id=None,
        complaint_id=complaint.id,
        jurisdiction_id=complaint.jurisdiction_id,
        notice_type=NoticeType.ESCALATION_DIRECTIVE,
        status=NoticeStatus.OPEN,
        reason=(
            f"Automated Tier-2 Escalation Directive: Grievance {orig_id} "
            f"(Auto-refiled 181 Docket: {refiled_id}) remained unactioned ({trigger_reason})."
        ),
        repeated_complaint_count_snapshot=complaint.reminder_count,
        created_at=now_utc,
    )
    db.add(notice)
    return True


def run_auto_escalation_sweep(
    db: Session,
    now: datetime | None = None,
    complaint_id: UUID | None = None,
    dry_run: bool = False,
    policy: EscalationPolicy | None = None,
) -> AutoEscalationSweepResult:
    """Scan active complaints, auto-escalate appellate tiers, and auto-refile via Sampark 181."""
    pol = policy or EscalationPolicy.from_settings()
    now_utc = _as_utc(now) or datetime.now(UTC)

    stmt = (
        select(Complaint)
        .options(
            joinedload(Complaint.authority),
            joinedload(Complaint.channel),
        )
        .where(
            Complaint.status.in_(ACTIVE_QUEUE_STATUSES),
            Complaint.submitted_at.is_not(None),
            Complaint.escalation_level < 2,
        )
        .order_by(Complaint.submitted_at.asc())
    )
    if complaint_id is not None:
        stmt = stmt.where(Complaint.id == complaint_id)

    candidates = list(db.scalars(stmt).unique().all())
    adapter = RajasthanSamparkAdapter()

    actions: list[AutoEscalationActionItem] = []
    eligible_count = 0
    escalated_count = 0
    notices_issued = 0

    for comp in candidates:
        assessment = evaluate_escalation_candidate(comp, now=now_utc, policy=pol)
        if not assessment.eligible or not assessment.trigger_code or not assessment.trigger_reason:
            continue

        eligible_count += 1
        prev_level = comp.escalation_level
        new_level = assessment.target_level
        prev_tier = comp.assigned_officer_tier or get_officer_tier(comp.category, prev_level)
        new_tier = get_officer_tier(comp.category, new_level)

        if dry_run:
            actions.append(
                AutoEscalationActionItem(
                    complaint_id=comp.id,
                    external_grievance_id=comp.external_grievance_id,
                    refiled_grievance_id=comp.refiled_grievance_id,
                    previous_level=prev_level,
                    new_level=new_level,
                    previous_officer_tier=prev_tier,
                    new_officer_tier=new_tier,
                    trigger_code=assessment.trigger_code,
                    trigger_reason=assessment.trigger_reason,
                    accountability_notice_issued=False,
                )
            )
            continue

        refiled_id, gateway_ack = _generate_unique_refiled_id(
            db=db,
            adapter=adapter,
            complaint=comp,
            new_level=new_level,
            new_tier=new_tier,
            trigger_reason=assessment.trigger_reason,
        )

        comp.escalation_level = new_level
        comp.assigned_officer_tier = new_tier
        comp.reminder_count += 1
        comp.auto_escalated = True
        comp.auto_refiled_count += 1
        comp.refiled_grievance_id = refiled_id
        comp.escalated_at = now_utc
        comp.last_auto_escalation_at = now_utc
        comp.next_auto_escalation_at = (
            now_utc + timedelta(hours=pol.tier2_cooldown_hours)
            if new_level < 2
            else None
        )

        db.add(
            ComplaintEvent(
                complaint_id=comp.id,
                actor_user_id=None,
                actor_role="system",
                event_type="auto_escalated",
                title=f"Auto-Escalated & Refiled (Level {new_level})",
                description=f"{assessment.trigger_reason}. {gateway_ack}",
                from_status=comp.status.value,
                to_status=comp.status.value,
                officer_tier=new_tier,
                created_at=now_utc,
            )
        )

        orig_id = comp.external_grievance_id or str(comp.id)[:8].upper()
        notif_title = f"Auto-Escalated to Level {new_level} & Refiled on 181"
        notif_message = (
            f"No action was taken on Grievance {orig_id} ({assessment.trigger_reason}). "
            f"Jan Sarathi automatically escalated your complaint from {prev_tier} to {new_tier} "
            f"and refiled it under Rajasthan Sampark 181 Docket {refiled_id}."
        )

        db.add(
            CitizenNotification(
                user_id=comp.user_id,
                complaint_id=comp.id,
                case_id=comp.case_id,
                notification_type="auto_escalated",
                title=notif_title,
                message=notif_message,
                refiled_grievance_id=refiled_id,
                escalation_level=new_level,
                created_at=now_utc,
            )
        )

        db.add(
            Message(
                case_id=comp.case_id,
                content=f"⚡ [Automated SLA Watchdog Update] {notif_message}",
                created_at=now_utc,
            )
        )

        notice_issued = False
        if new_level >= 2 and pol.auto_issue_notice_at_tier2:
            notice_issued = _maybe_issue_tier2_accountability_notice(
                db=db,
                complaint=comp,
                trigger_reason=assessment.trigger_reason,
                refiled_id=refiled_id,
                now_utc=now_utc,
            )
            if notice_issued:
                notices_issued += 1

        escalated_count += 1
        actions.append(
            AutoEscalationActionItem(
                complaint_id=comp.id,
                external_grievance_id=comp.external_grievance_id,
                refiled_grievance_id=refiled_id,
                previous_level=prev_level,
                new_level=new_level,
                previous_officer_tier=prev_tier,
                new_officer_tier=new_tier,
                trigger_code=assessment.trigger_code,
                trigger_reason=assessment.trigger_reason,
                accountability_notice_issued=notice_issued,
            )
        )

    if not dry_run and escalated_count > 0:
        db.commit()

    return AutoEscalationSweepResult(
        ran_at=now_utc,
        dry_run=dry_run,
        scanned_count=len(candidates),
        eligible_count=eligible_count,
        escalated_count=escalated_count,
        accountability_notices_issued=notices_issued,
        actions=actions,
    )
