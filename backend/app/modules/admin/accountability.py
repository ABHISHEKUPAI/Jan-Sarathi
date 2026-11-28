"""Official Inaction & Repeat-Complaint Accountability Scoring Engine."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.modules.admin.priority import (
    ACTIVE_QUEUE_STATUSES,
    ADMIN_VISIBLE_STATUSES,
    AreaContext,
    PriorityScoreResult,
    _as_utc,
    build_jurisdiction_lookup,
    compute_area_category_repeats,
    compute_priority_score,
    resolve_complaint_area,
)
from app.modules.auth.models import User, UserRole
from app.modules.complaints.models import (
    Complaint,
    ComplaintStatus,
    NoticeStatus,
    OfficialAccountabilityNotice,
)
from app.modules.jurisdiction.service import get_jurisdiction_subtree_ids

RISK_RANK: dict[str, int] = {
    "NON_RESPONSIVE": 0,
    "AT_RISK": 1,
    "ON_TRACK": 2,
}


@dataclass
class OfficialComplaintRecord:
    complaint: Complaint
    area: AreaContext
    score: PriorityScoreResult


@dataclass
class OfficialAccountabilityRecord:
    official: User
    authority_name: str | None
    jurisdiction_name: str | None
    total_assigned: int
    open_assigned: int
    resolved_count: int
    unacknowledged_count: int
    unacknowledged_overdue_count: int
    stale_in_progress_count: int
    sla_breached_count: int
    ignored_repeated_complaints_count: int
    total_reminders_received: int
    chronic_repeat_clusters: int
    reopened_complaints_count: int
    avg_first_response_hours: float | None
    avg_resolution_hours: float | None
    open_notices_count: int
    total_notices_count: int
    inaction_risk_score: int
    risk_status: str
    risk_reasons: list[str] = field(default_factory=list)
    assigned_records: list[OfficialComplaintRecord] = field(default_factory=list)


def _classify_official_risk(
    ignored_repeated: int,
    unack_overdue: int,
    sla_breached: int,
    stale_work: int,
    total_reminders: int,
    reopened_count: int,
    open_notices: int,
) -> tuple[int, str, list[str]]:
    risk_score = (
        ignored_repeated * 25
        + unack_overdue * 15
        + sla_breached * 12
        + stale_work * 10
        + min(20, total_reminders * 4)
        + reopened_count * 8
    )

    reasons: list[str] = []
    if ignored_repeated > 0:
        reasons.append(
            f"{ignored_repeated} repeated/escalated complaint(s) lacking timely action"
        )
    if unack_overdue > 0:
        reasons.append(f"{unack_overdue} complaint(s) untouched for 24h+")
    if sla_breached > 0:
        reasons.append(f"{sla_breached} active SLA deadline(s) breached")
    if stale_work > 0:
        reasons.append(f"{stale_work} in-progress case(s) stalled 48h+ without update")
    if reopened_count > 0:
        reasons.append(f"{reopened_count} prematurely closed case(s) reopened")
    if open_notices > 0:
        reasons.append(f"{open_notices} unresolved accountability notice(s)")

    if (
        ignored_repeated >= 2
        or (ignored_repeated >= 1 and unack_overdue >= 1)
        or risk_score >= 55
    ):
        status = "NON_RESPONSIVE"
    elif (
        ignored_repeated >= 1
        or unack_overdue >= 1
        or sla_breached >= 1
        or stale_work >= 1
        or risk_score >= 20
    ):
        status = "AT_RISK"
    else:
        status = "ON_TRACK"

    return risk_score, status, reasons


def compute_official_accountability(
    db: Session,
    actor: User,
    authority_id: UUID | None = None,
    jurisdiction_id: UUID | None = None,
    now: datetime | None = None,
) -> list[OfficialAccountabilityRecord]:
    """Evaluate all scoped officials on responsiveness and ignored repeated complaints."""
    now_utc = _as_utc(now) or datetime.now(UTC)

    stmt = (
        select(User)
        .options(joinedload(User.authority), joinedload(User.jurisdiction))
        .where(User.role == UserRole.OFFICIAL)
        .order_by(User.full_name.asc())
    )
    officials = list(db.scalars(stmt).unique().all())

    allowed_jur_ids: set[UUID] | None = None
    if actor.jurisdiction_id is not None:
        allowed_jur_ids = get_jurisdiction_subtree_ids(db, actor.jurisdiction_id)

    filter_jur_ids: set[UUID] | None = None
    if jurisdiction_id is not None:
        filter_jur_ids = get_jurisdiction_subtree_ids(db, jurisdiction_id)

    visible_complaints = list(
        db.scalars(
            select(Complaint)
            .options(
                joinedload(Complaint.user),
                joinedload(Complaint.assigned_official),
                joinedload(Complaint.authority),
                joinedload(Complaint.channel),
            )
            .where(Complaint.status.in_(ADMIN_VISIBLE_STATUSES))
        )
        .unique()
        .all()
    )
    jur_lookup = build_jurisdiction_lookup(db)
    repeats_map = compute_area_category_repeats(visible_complaints, jur_lookup)

    notices = list(db.scalars(select(OfficialAccountabilityNotice)).all())
    notices_by_official: dict[UUID, list[OfficialAccountabilityNotice]] = {}
    for n in notices:
        notices_by_official.setdefault(n.official_id, []).append(n)

    records_by_official: dict[UUID, list[OfficialComplaintRecord]] = {}
    for comp in visible_complaints:
        if comp.assigned_official_id is None:
            continue
        area = resolve_complaint_area(comp, jur_lookup)
        repeat_count = repeats_map.get(
            (area.area_key, (comp.category or "general").lower()), 1
        )
        score = compute_priority_score(comp, repeat_area_count=repeat_count, now=now_utc)
        records_by_official.setdefault(comp.assigned_official_id, []).append(
            OfficialComplaintRecord(complaint=comp, area=area, score=score)
        )

    results: list[OfficialAccountabilityRecord] = []
    for off in officials:
        if (
            allowed_jur_ids is not None
            and off.jurisdiction_id is not None
            and off.jurisdiction_id not in allowed_jur_ids
        ):
            continue
        if authority_id is not None and off.authority_id != authority_id:
            continue
        if filter_jur_ids is not None and (
            off.jurisdiction_id is None or off.jurisdiction_id not in filter_jur_ids
        ):
            continue

        assigned = records_by_official.get(off.id, [])
        open_records = [r for r in assigned if r.complaint.status in ACTIVE_QUEUE_STATUSES]
        resolved_records = [
            r
            for r in assigned
            if r.complaint.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED)
        ]

        unacknowledged_count = sum(
            1 for r in open_records if r.complaint.acknowledged_at is None
        )
        unack_overdue = sum(1 for r in open_records if r.score.is_unacknowledged_alert)
        stale_work = sum(1 for r in open_records if r.score.is_stale_in_progress)
        sla_breached = sum(1 for r in open_records if r.score.is_overdue)
        ignored_repeated = sum(1 for r in open_records if r.score.is_repeated_unactioned)
        total_reminders = sum(r.complaint.reminder_count for r in assigned)
        reopened_count = sum(1 for r in assigned if r.complaint.reopened_count > 0)

        chronic_clusters = len(
            {
                (r.area.area_key, (r.complaint.category or "general").lower())
                for r in open_records
                if r.score.repeat_area_count >= 2
            }
        )

        ack_durations: list[float] = []
        for r in assigned:
            sub_at = _as_utc(r.complaint.submitted_at) or _as_utc(r.complaint.created_at)
            ack_at = _as_utc(r.complaint.acknowledged_at)
            if sub_at and ack_at:
                ack_durations.append(max(0.0, (ack_at - sub_at).total_seconds() / 3600.0))

        res_durations: list[float] = []
        for r in resolved_records:
            sub_at = _as_utc(r.complaint.submitted_at) or _as_utc(r.complaint.created_at)
            res_at = _as_utc(r.complaint.resolved_at)
            if sub_at and res_at:
                res_durations.append(max(0.0, (res_at - sub_at).total_seconds() / 3600.0))

        off_notices = notices_by_official.get(off.id, [])
        open_notices = sum(1 for n in off_notices if n.status == NoticeStatus.OPEN)

        risk_score, risk_status, risk_reasons = _classify_official_risk(
            ignored_repeated=ignored_repeated,
            unack_overdue=unack_overdue,
            sla_breached=sla_breached,
            stale_work=stale_work,
            total_reminders=total_reminders,
            reopened_count=reopened_count,
            open_notices=open_notices,
        )

        results.append(
            OfficialAccountabilityRecord(
                official=off,
                authority_name=off.authority.name if off.authority else None,
                jurisdiction_name=off.jurisdiction.name if off.jurisdiction else None,
                total_assigned=len(assigned),
                open_assigned=len(open_records),
                resolved_count=len(resolved_records),
                unacknowledged_count=unacknowledged_count,
                unacknowledged_overdue_count=unack_overdue,
                stale_in_progress_count=stale_work,
                sla_breached_count=sla_breached,
                ignored_repeated_complaints_count=ignored_repeated,
                total_reminders_received=total_reminders,
                chronic_repeat_clusters=chronic_clusters,
                reopened_complaints_count=reopened_count,
                avg_first_response_hours=(
                    round(sum(ack_durations) / len(ack_durations), 1)
                    if ack_durations
                    else None
                ),
                avg_resolution_hours=(
                    round(sum(res_durations) / len(res_durations), 1)
                    if res_durations
                    else None
                ),
                open_notices_count=open_notices,
                total_notices_count=len(off_notices),
                inaction_risk_score=risk_score,
                risk_status=risk_status,
                risk_reasons=risk_reasons,
                assigned_records=assigned,
            )
        )

    results.sort(
        key=lambda r: (
            RISK_RANK.get(r.risk_status, 9),
            -r.ignored_repeated_complaints_count,
            -r.inaction_risk_score,
            -r.sla_breached_count,
            -r.unacknowledged_overdue_count,
            r.official.full_name,
        )
    )
    return results
