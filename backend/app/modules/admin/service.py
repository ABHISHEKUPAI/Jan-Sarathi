"""Service layer for government official queue, area priority overview, and resolution actions."""

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.modules.admin.accountability import (
    OfficialAccountabilityRecord,
    compute_official_accountability,
)
from app.modules.admin.priority import (
    ACTIVE_QUEUE_STATUSES,
    ADMIN_VISIBLE_STATUSES,
    AreaContext,
    PriorityScoreResult,
    build_jurisdiction_lookup,
    compute_area_category_repeats,
    compute_priority_score,
    resolve_complaint_area,
)
from app.modules.admin.schemas import (
    AccountabilityWatchlistResponse,
    AccountabilityWatchlistSummary,
    AdminComplaintDetailResponse,
    AdminComplaintEventItem,
    AdminComplaintItem,
    AdminComplaintQueueResponse,
    AdminOverviewMetrics,
    AdminPriorityOverrideRequest,
    AdminReassignRequest,
    AdminStatusUpdateRequest,
    AreaPriorityOverviewResponse,
    AreaPrioritySummary,
    IssueNoticeRequest,
    OfficialAccountabilitySummary,
    OfficialAccountResponse,
    OfficialCreateRequest,
    OfficialNoticeItem,
    OfficialScorecardResponse,
    OfficialUpdateRequest,
    PriorityFactorSchema,
    RespondNoticeRequest,
)
from app.modules.auth.models import User, UserRole
from app.modules.complaints.models import (
    Complaint,
    ComplaintEvent,
    ComplaintStatus,
    NoticeStatus,
    OfficialAccountabilityNotice,
)
from app.modules.jurisdiction.models import Authority, Jurisdiction, JurisdictionLevel
from app.modules.jurisdiction.service import get_jurisdiction_subtree_ids

ALLOWED_STATUS_TRANSITIONS: dict[ComplaintStatus, set[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: {
        ComplaintStatus.ACKNOWLEDGED,
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.RESOLVED,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.ACKNOWLEDGED: {
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.RESOLVED,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.IN_PROGRESS: {
        ComplaintStatus.RESOLVED,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.RESOLVED: {
        ComplaintStatus.CLOSED,
        ComplaintStatus.IN_PROGRESS,
    },
    ComplaintStatus.CLOSED: {
        ComplaintStatus.IN_PROGRESS,
    },
    ComplaintStatus.REJECTED: {
        ComplaintStatus.SUBMITTED,
    },
}

STATUS_EVENT_TITLES: dict[ComplaintStatus, str] = {
    ComplaintStatus.ACKNOWLEDGED: "Acknowledged by Official",
    ComplaintStatus.IN_PROGRESS: "Field Action Started",
    ComplaintStatus.RESOLVED: "Issue Marked Resolved",
    ComplaintStatus.CLOSED: "Case Closed",
    ComplaintStatus.REJECTED: "Grievance Rejected",
    ComplaintStatus.SUBMITTED: "Reopened for Action",
}


def _is_complaint_in_scope(
    complaint: Complaint,
    actor: User,
    allowed_jur_ids: set[UUID] | None,
    include_unmapped_for_root_admin: bool,
) -> bool:
    if complaint.status not in ADMIN_VISIBLE_STATUSES:
        return False
    if actor.authority_id is not None and complaint.authority_id != actor.authority_id:
        return False
    if allowed_jur_ids is not None:
        if complaint.jurisdiction_id is None:
            return include_unmapped_for_root_admin
        if complaint.jurisdiction_id not in allowed_jur_ids:
            return False
    return True


def _get_scope_context(
    db: Session,
    actor: User,
) -> tuple[set[UUID] | None, bool]:
    if actor.jurisdiction_id is None:
        return None, True
    allowed = get_jurisdiction_subtree_ids(db, actor.jurisdiction_id)
    jur = db.get(Jurisdiction, actor.jurisdiction_id)
    is_root_admin = bool(
        actor.role == UserRole.AUTHORITY_ADMIN
        and jur is not None
        and jur.level in (JurisdictionLevel.LOCAL_BODY, JurisdictionLevel.DISTRICT, JurisdictionLevel.STATE)
    )
    return allowed, is_root_admin


def _load_visible_complaints(db: Session) -> list[Complaint]:
    statement = (
        select(Complaint)
        .options(
            joinedload(Complaint.user),
            joinedload(Complaint.assigned_official),
            joinedload(Complaint.authority),
            joinedload(Complaint.channel),
        )
        .where(Complaint.status.in_(ADMIN_VISIBLE_STATUSES))
    )
    return list(db.scalars(statement).unique().all())


def _to_admin_item(
    complaint: Complaint,
    area: AreaContext,
    score: PriorityScoreResult,
) -> AdminComplaintItem:
    return AdminComplaintItem(
        id=complaint.id,
        case_id=complaint.case_id,
        external_grievance_id=complaint.external_grievance_id,
        status=complaint.status,
        category=complaint.category,
        location_address=complaint.location_address,
        location_ward=complaint.location_ward,
        area_key=area.area_key,
        area_name=area.area_name,
        zone_id=area.zone_id,
        zone_name=area.zone_name,
        ward_id=area.ward_id,
        ward_name=area.ward_name,
        authority_id=complaint.authority_id,
        authority_name=complaint.authority.name if complaint.authority else None,
        channel_name=complaint.channel.name if complaint.channel else None,
        assigned_official_id=complaint.assigned_official_id,
        assigned_official_name=(
            complaint.assigned_official.full_name if complaint.assigned_official else None
        ),
        assigned_official_email=(
            complaint.assigned_official.email if complaint.assigned_official else None
        ),
        assigned_official_designation=(
            complaint.assigned_official.designation if complaint.assigned_official else None
        ),
        assigned_officer_tier=complaint.assigned_officer_tier,
        submitted_at=complaint.submitted_at,
        expected_resolution_days=complaint.expected_resolution_days,
        expected_completion_date=complaint.expected_completion_date,
        acknowledged_at=complaint.acknowledged_at,
        last_official_action_at=complaint.last_official_action_at,
        resolved_at=complaint.resolved_at,
        resolution_notes=complaint.resolution_notes,
        escalation_level=complaint.escalation_level,
        reminder_count=complaint.reminder_count,
        reopened_count=complaint.reopened_count,
        auto_escalated=complaint.auto_escalated,
        auto_refiled_count=complaint.auto_refiled_count,
        refiled_grievance_id=complaint.refiled_grievance_id,
        next_auto_escalation_at=complaint.next_auto_escalation_at,
        has_evidence=complaint.has_evidence,
        evidence_verified=complaint.evidence_verified,
        evidence_confidence=complaint.evidence_confidence,
        upvote_count=int(getattr(complaint, "upvote_count", 0) or 0),
        gps_latitude=complaint.gps_latitude,
        gps_longitude=complaint.gps_longitude,
        priority_score=score.effective_score,
        automated_priority_score=score.automated_score,
        priority_band=score.priority_band,
        is_manual_override=score.is_manual_override,
        priority_override_reason=complaint.priority_override_reason,
        repeat_area_count=score.repeat_area_count,
        is_overdue=score.is_overdue,
        days_overdue=score.days_overdue,
        days_remaining=score.days_remaining,
        hours_since_submission=score.hours_since_submission,
        is_unacknowledged_alert=score.is_unacknowledged_alert,
        is_stale_in_progress=score.is_stale_in_progress,
        is_repeated_unactioned=score.is_repeated_unactioned,
        priority_factors=[
            PriorityFactorSchema(key=f.key, label=f.label, points=f.points)
            for f in score.factors
        ],
    )


def _priority_sort_key(item: AdminComplaintItem) -> tuple:
    is_active = 0 if item.status in ACTIVE_QUEUE_STATUSES else 1
    deadline_ts = (
        item.expected_completion_date.timestamp()
        if item.expected_completion_date
        else float("inf")
    )
    sub_ts = item.submitted_at.timestamp() if item.submitted_at else float("inf")
    return (
        is_active,
        -item.priority_score,
        -item.escalation_level,
        -item.reminder_count,
        deadline_ts,
        sub_ts,
    )


def _score_scoped_items(
    db: Session,
    actor: User,
    now: datetime | None = None,
) -> list[AdminComplaintItem]:
    now_utc = now or datetime.now(UTC)
    jur_lookup = build_jurisdiction_lookup(db)
    all_visible = _load_visible_complaints(db)
    repeats_map = compute_area_category_repeats(all_visible, jur_lookup)

    allowed_jur_ids, include_unmapped = _get_scope_context(db, actor)

    scored_items: list[AdminComplaintItem] = []
    for comp in all_visible:
        if not _is_complaint_in_scope(comp, actor, allowed_jur_ids, include_unmapped):
            continue
        area = resolve_complaint_area(comp, jur_lookup)
        cat_key = (comp.category or "general").lower()
        repeat_count = repeats_map.get((area.area_key, cat_key), 1)
        score = compute_priority_score(comp, repeat_area_count=repeat_count, now=now_utc)
        scored_items.append(_to_admin_item(comp, area, score))

    scored_items.sort(key=_priority_sort_key)
    return scored_items


def get_area_priority_overview(
    db: Session,
    actor: User,
    group_by: Literal["ward", "zone"] = "ward",
    authority_id: UUID | None = None,
    category: str | None = None,
    top_issues_per_area: int = 3,
) -> AreaPriorityOverviewResponse:
    """Aggregate scoped complaints into respective areas sorted by urgency & inaction."""
    items = _score_scoped_items(db, actor)
    if authority_id is not None:
        items = [i for i in items if i.authority_id == authority_id]
    if category is not None:
        items = [i for i in items if i.category == category]

    active_items = [i for i in items if i.status in ACTIVE_QUEUE_STATUSES]
    resolved_count = sum(
        1 for i in items if i.status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED)
    )

    overview = AdminOverviewMetrics(
        total_visible=len(items),
        open_count=len(active_items),
        critical_count=sum(1 for i in active_items if i.priority_band == "CRITICAL"),
        high_count=sum(1 for i in active_items if i.priority_band == "HIGH"),
        breached_count=sum(1 for i in active_items if i.is_overdue),
        unacknowledged_count=sum(1 for i in active_items if i.is_unacknowledged_alert),
        repeated_unactioned_count=sum(1 for i in active_items if i.is_repeated_unactioned),
        resolved_count=resolved_count,
    )

    grouped: dict[str, list[AdminComplaintItem]] = defaultdict(list)
    for item in active_items:
        if group_by == "zone":
            key = f"zone:{item.zone_id}" if item.zone_id else "zone:unmapped"
        else:
            key = item.area_key
        grouped[key].append(item)

    area_summaries: list[AreaPrioritySummary] = []
    for key, area_items in grouped.items():
        area_items.sort(key=_priority_sort_key)
        sample = area_items[0]
        scores = [i.priority_score for i in area_items]
        cat_counts = Counter(i.category for i in area_items if i.category)
        top_category = cat_counts.most_common(1)[0][0] if cat_counts else None

        area_summaries.append(
            AreaPrioritySummary(
                area_key=key,
                area_name=sample.zone_name if group_by == "zone" else sample.area_name,
                zone_id=sample.zone_id,
                zone_name=sample.zone_name,
                ward_id=None if group_by == "zone" else sample.ward_id,
                open_count=len(area_items),
                critical_count=sum(1 for i in area_items if i.priority_band == "CRITICAL"),
                high_count=sum(1 for i in area_items if i.priority_band == "HIGH"),
                breached_count=sum(1 for i in area_items if i.is_overdue),
                unacknowledged_count=sum(1 for i in area_items if i.is_unacknowledged_alert),
                repeated_unactioned_count=sum(1 for i in area_items if i.is_repeated_unactioned),
                total_reminders=sum(i.reminder_count for i in area_items),
                max_priority_score=max(scores),
                avg_priority_score=round(sum(scores) / len(scores), 1),
                top_category=top_category,
                top_issues=area_items[:top_issues_per_area],
            )
        )

    area_summaries.sort(
        key=lambda a: (
            -a.max_priority_score,
            -a.repeated_unactioned_count,
            -a.breached_count,
            -a.open_count,
            a.area_name,
        )
    )

    return AreaPriorityOverviewResponse(
        group_by=group_by,
        overview=overview,
        areas=area_summaries,
    )


def list_admin_complaints(
    db: Session,
    actor: User,
    zone_id: UUID | None = None,
    ward_id: UUID | None = None,
    area_key: str | None = None,
    authority_id: UUID | None = None,
    assigned_official_id: UUID | None = None,
    category: str | None = None,
    status_filter: ComplaintStatus | None = None,
    active_only: bool = True,
    priority_band: str | None = None,
    only_overdue: bool = False,
    only_escalated: bool = False,
    only_unacknowledged: bool = False,
    only_repeated: bool = False,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> AdminComplaintQueueResponse:
    """Return paginated priority-ordered grievances scoped to the official/authority."""
    items = _score_scoped_items(db, actor)

    if status_filter is not None:
        items = [i for i in items if i.status == status_filter]
    elif active_only:
        items = [i for i in items if i.status in ACTIVE_QUEUE_STATUSES]

    if zone_id is not None:
        items = [i for i in items if i.zone_id == zone_id]
    if ward_id is not None:
        items = [i for i in items if i.ward_id == ward_id]
    if area_key is not None:
        items = [i for i in items if i.area_key == area_key]
    if authority_id is not None:
        items = [i for i in items if i.authority_id == authority_id]
    if assigned_official_id is not None:
        items = [i for i in items if i.assigned_official_id == assigned_official_id]
    if category is not None:
        items = [i for i in items if i.category == category]
    if priority_band is not None:
        band_upper = priority_band.strip().upper()
        items = [i for i in items if i.priority_band == band_upper]
    if only_overdue:
        items = [i for i in items if i.is_overdue]
    if only_escalated:
        items = [i for i in items if i.escalation_level > 0 or i.reminder_count > 0]
    if only_unacknowledged:
        items = [i for i in items if i.is_unacknowledged_alert or i.acknowledged_at is None]
    if only_repeated:
        items = [
            i
            for i in items
            if i.reminder_count > 0 or i.escalation_level > 0 or i.repeat_area_count >= 2
        ]
    if search:
        q = search.strip().lower()
        items = [
            i
            for i in items
            if (i.external_grievance_id and q in i.external_grievance_id.lower())
            or (i.location_address and q in i.location_address.lower())
            or (i.location_ward and q in i.location_ward.lower())
            or (i.area_name and q in i.area_name.lower())
            or (i.category and q in i.category.lower())
        ]

    total = len(items)
    sliced = items[offset : offset + limit]
    return AdminComplaintQueueResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=sliced,
    )


def _get_scoped_complaint_or_403(
    db: Session,
    actor: User,
    complaint_id: UUID,
) -> Complaint:
    complaint = db.scalar(
        select(Complaint)
        .execution_options(populate_existing=True)
        .options(
            joinedload(Complaint.user),
            joinedload(Complaint.assigned_official),
            joinedload(Complaint.authority),
            joinedload(Complaint.channel),
            joinedload(Complaint.events).joinedload(ComplaintEvent.actor),
        )
        .where(Complaint.id == complaint_id)
    )
    if complaint is None or complaint.status not in ADMIN_VISIBLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submitted complaint not found",
        )

    allowed_jur_ids, include_unmapped = _get_scope_context(db, actor)
    if not _is_complaint_in_scope(complaint, actor, allowed_jur_ids, include_unmapped):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Complaint lies outside your assigned jurisdiction or authority wing",
        )

    return complaint


def get_admin_complaint_detail(
    db: Session,
    actor: User,
    complaint_id: UUID,
) -> AdminComplaintDetailResponse:
    """Retrieve complete complaint details, priority breakdown, and audit events."""
    complaint = _get_scoped_complaint_or_403(db, actor, complaint_id)
    jur_lookup = build_jurisdiction_lookup(db)
    all_visible = _load_visible_complaints(db)
    repeats_map = compute_area_category_repeats(all_visible, jur_lookup)

    area = resolve_complaint_area(complaint, jur_lookup)
    repeat_count = repeats_map.get(
        (area.area_key, (complaint.category or "general").lower()), 1
    )
    score = compute_priority_score(complaint, repeat_area_count=repeat_count)
    base_item = _to_admin_item(complaint, area, score)

    events_out = [
        AdminComplaintEventItem(
            id=e.id,
            event_type=e.event_type,
            title=e.title,
            description=e.description,
            from_status=e.from_status,
            to_status=e.to_status,
            officer_tier=e.officer_tier,
            actor_role=e.actor_role,
            actor_name=e.actor.full_name if e.actor else None,
            created_at=e.created_at,
        )
        for e in complaint.events
    ]

    return AdminComplaintDetailResponse(
        **base_item.model_dump(),
        description_original=complaint.description_original,
        description_draft=complaint.description_draft,
        citizen_name=complaint.user.full_name if complaint.user else None,
        citizen_email=complaint.user.email if complaint.user else None,
        events=events_out,
    )


def update_complaint_status(
    db: Session,
    actor: User,
    complaint_id: UUID,
    payload: AdminStatusUpdateRequest,
) -> AdminComplaintDetailResponse:
    """Transition an official complaint status and record an immutable audit event."""
    complaint = _get_scoped_complaint_or_403(db, actor, complaint_id)
    old_status = complaint.status
    new_status = payload.status

    if new_status == old_status:
        return get_admin_complaint_detail(db, actor, complaint_id)

    allowed_targets = ALLOWED_STATUS_TRANSITIONS.get(old_status, set())
    if new_status not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition complaint from '{old_status.value}' to '{new_status.value}'",
        )

    is_reopen = old_status in (
        ComplaintStatus.RESOLVED,
        ComplaintStatus.CLOSED,
        ComplaintStatus.REJECTED,
    ) and new_status in (ComplaintStatus.IN_PROGRESS, ComplaintStatus.SUBMITTED)

    if (
        old_status in (ComplaintStatus.CLOSED, ComplaintStatus.REJECTED)
        and actor.role != UserRole.AUTHORITY_ADMIN
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the main authority can reopen a closed or rejected grievance",
        )

    if new_status in (ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED) and (
        not payload.notes or len(payload.notes.strip()) < 5
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Detailed official remarks (min 5 characters) are required to resolve or reject",
        )

    now = datetime.now(UTC)
    complaint.status = new_status
    complaint.last_official_action_at = now

    if complaint.acknowledged_at is None and new_status in (
        ComplaintStatus.ACKNOWLEDGED,
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.RESOLVED,
    ):
        complaint.acknowledged_at = now
        if new_status in (ComplaintStatus.ACKNOWLEDGED, ComplaintStatus.IN_PROGRESS):
            complaint.next_auto_escalation_at = complaint.expected_completion_date

    if complaint.assigned_official_id is None and actor.role == UserRole.OFFICIAL:
        complaint.assigned_official_id = actor.id
        complaint.assigned_at = complaint.assigned_at or now

    if new_status == ComplaintStatus.RESOLVED:
        complaint.resolved_at = now
        complaint.resolution_notes = payload.notes
        complaint.next_auto_escalation_at = None
    elif new_status == ComplaintStatus.CLOSED:
        complaint.next_auto_escalation_at = None
    elif new_status == ComplaintStatus.REJECTED:
        complaint.resolution_notes = payload.notes
        complaint.next_auto_escalation_at = None
    elif is_reopen:
        complaint.reopened_count += 1
        complaint.resolved_at = None
        complaint.next_auto_escalation_at = complaint.expected_completion_date

    actor_label = f"{actor.full_name} ({actor.designation or actor.role.value})"
    event_type = "reopened" if is_reopen else new_status.value
    title = "Grievance Reopened" if is_reopen else STATUS_EVENT_TITLES.get(new_status, "Status Updated")
    note_suffix = f" Notes: {payload.notes}" if payload.notes else ""
    description = f"{actor_label} updated status from {old_status.value} to {new_status.value}.{note_suffix}"

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=actor.id,
            actor_role=actor.role.value,
            event_type=event_type,
            title=title,
            description=description,
            from_status=old_status.value,
            to_status=new_status.value,
            officer_tier=complaint.assigned_officer_tier,
            created_at=now,
        )
    )

    db.commit()
    db.expire(complaint)
    return get_admin_complaint_detail(db, actor, complaint_id)


def reassign_complaint(
    db: Session,
    actor: User,
    complaint_id: UUID,
    payload: AdminReassignRequest,
) -> AdminComplaintDetailResponse:
    """Reassign a grievance to a specific official, department wing, or officer tier."""
    if (
        payload.assigned_official_id is None
        and payload.authority_id is None
        and not payload.assigned_officer_tier
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide assigned_official_id, authority_id, or assigned_officer_tier",
        )

    complaint = _get_scoped_complaint_or_403(db, actor, complaint_id)
    now = datetime.now(UTC)
    changes: list[str] = []

    if payload.authority_id is not None:
        auth_obj = db.get(Authority, payload.authority_id)
        if auth_obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target authority not found",
            )
        complaint.authority_id = auth_obj.id
        changes.append(f"wing -> {auth_obj.name}")

    if payload.assigned_official_id is not None:
        target_official = db.get(User, payload.assigned_official_id)
        if target_official is None or not target_official.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target official not found or inactive",
            )
        if target_official.role not in (UserRole.OFFICIAL, UserRole.AUTHORITY_ADMIN):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target user is not a government official",
            )
        complaint.assigned_official_id = target_official.id
        complaint.assigned_at = now
        changes.append(f"official -> {target_official.full_name}")

    if payload.assigned_officer_tier:
        complaint.assigned_officer_tier = payload.assigned_officer_tier
        changes.append(f"tier -> {payload.assigned_officer_tier}")

    complaint.last_official_action_at = now

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=actor.id,
            actor_role=actor.role.value,
            event_type="reassigned",
            title="Grievance Reassigned",
            description=f"{actor.full_name} reassigned ({', '.join(changes)}). Reason: {payload.reason}",
            from_status=complaint.status.value,
            to_status=complaint.status.value,
            officer_tier=complaint.assigned_officer_tier,
            created_at=now,
        )
    )

    db.commit()
    db.expire(complaint)
    return get_admin_complaint_detail(db, actor, complaint_id)


def override_complaint_priority(
    db: Session,
    actor: User,
    complaint_id: UUID,
    payload: AdminPriorityOverrideRequest,
) -> AdminComplaintDetailResponse:
    """Allow the main authority to manually set or clear priority override."""
    complaint = _get_scoped_complaint_or_403(db, actor, complaint_id)
    now = datetime.now(UTC)

    complaint.priority_override = payload.priority_override
    complaint.priority_override_reason = (
        payload.reason if payload.priority_override is not None else None
    )
    complaint.last_official_action_at = now

    action_text = (
        f"Priority score manually set to {payload.priority_override}"
        if payload.priority_override is not None
        else "Manual priority override cleared (restored automated scoring)"
    )

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_user_id=actor.id,
            actor_role=actor.role.value,
            event_type="priority_overridden",
            title="Priority Override Updated",
            description=f"{actor.full_name}: {action_text}. Reason: {payload.reason}",
            from_status=complaint.status.value,
            to_status=complaint.status.value,
            officer_tier=complaint.assigned_officer_tier,
            created_at=now,
        )
    )

    db.commit()
    db.expire(complaint)
    return get_admin_complaint_detail(db, actor, complaint_id)


def _to_accountability_summary(
    rec: OfficialAccountabilityRecord,
) -> OfficialAccountabilitySummary:
    return OfficialAccountabilitySummary(
        official_id=rec.official.id,
        full_name=rec.official.full_name,
        email=rec.official.email,
        designation=rec.official.designation,
        is_active=rec.official.is_active,
        authority_id=rec.official.authority_id,
        authority_name=rec.authority_name,
        jurisdiction_id=rec.official.jurisdiction_id,
        jurisdiction_name=rec.jurisdiction_name,
        total_assigned=rec.total_assigned,
        open_assigned=rec.open_assigned,
        resolved_count=rec.resolved_count,
        unacknowledged_count=rec.unacknowledged_count,
        unacknowledged_overdue_count=rec.unacknowledged_overdue_count,
        stale_in_progress_count=rec.stale_in_progress_count,
        sla_breached_count=rec.sla_breached_count,
        ignored_repeated_complaints_count=rec.ignored_repeated_complaints_count,
        total_reminders_received=rec.total_reminders_received,
        chronic_repeat_clusters=rec.chronic_repeat_clusters,
        reopened_complaints_count=rec.reopened_complaints_count,
        avg_first_response_hours=rec.avg_first_response_hours,
        avg_resolution_hours=rec.avg_resolution_hours,
        open_notices_count=rec.open_notices_count,
        total_notices_count=rec.total_notices_count,
        inaction_risk_score=rec.inaction_risk_score,
        risk_status=rec.risk_status,
        risk_reasons=rec.risk_reasons,
    )


def _to_notice_item(notice: OfficialAccountabilityNotice) -> OfficialNoticeItem:
    return OfficialNoticeItem(
        id=notice.id,
        official_id=notice.official_id,
        official_name=notice.official.full_name if notice.official else None,
        official_email=notice.official.email if notice.official else None,
        official_designation=notice.official.designation if notice.official else None,
        issued_by_id=notice.issued_by_id,
        issued_by_name=notice.issued_by.full_name if notice.issued_by else None,
        complaint_id=notice.complaint_id,
        external_grievance_id=(
            notice.complaint.external_grievance_id if notice.complaint else None
        ),
        jurisdiction_id=notice.jurisdiction_id,
        jurisdiction_name=notice.jurisdiction.name if notice.jurisdiction else None,
        notice_type=notice.notice_type,
        status=notice.status,
        reason=notice.reason,
        repeated_complaint_count_snapshot=notice.repeated_complaint_count_snapshot,
        official_response=notice.official_response,
        responded_at=notice.responded_at,
        resolved_at=notice.resolved_at,
        created_at=notice.created_at,
    )


def get_official_accountability_watchlist(
    db: Session,
    actor: User,
    risk_status: str | None = None,
    authority_id: UUID | None = None,
    jurisdiction_id: UUID | None = None,
    only_flagged: bool = False,
) -> AccountabilityWatchlistResponse:
    """Return officials ranked by inaction and ignored repeated complaints."""
    records = compute_official_accountability(
        db=db,
        actor=actor,
        authority_id=authority_id,
        jurisdiction_id=jurisdiction_id,
    )

    summary = AccountabilityWatchlistSummary(
        total_officials=len(records),
        non_responsive_count=sum(1 for r in records if r.risk_status == "NON_RESPONSIVE"),
        at_risk_count=sum(1 for r in records if r.risk_status == "AT_RISK"),
        on_track_count=sum(1 for r in records if r.risk_status == "ON_TRACK"),
        total_ignored_repeated_complaints=sum(
            r.ignored_repeated_complaints_count for r in records
        ),
        open_notices_count=sum(r.open_notices_count for r in records),
    )

    filtered = records
    if risk_status:
        rs_upper = risk_status.strip().upper()
        filtered = [r for r in filtered if r.risk_status == rs_upper]
    if only_flagged:
        filtered = [r for r in filtered if r.risk_status != "ON_TRACK"]

    return AccountabilityWatchlistResponse(
        summary=summary,
        officials=[_to_accountability_summary(r) for r in filtered],
    )


def get_official_scorecard(
    db: Session,
    actor: User,
    official_id: UUID,
) -> OfficialScorecardResponse:
    """Return full inaction metrics, stalled/repeated complaints, and notices for an official."""
    records = compute_official_accountability(db=db, actor=actor)
    match = next((r for r in records if r.official.id == official_id), None)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Official account not found in your jurisdiction",
        )

    open_items = [
        _to_admin_item(rec.complaint, rec.area, rec.score)
        for rec in match.assigned_records
        if rec.complaint.status in ACTIVE_QUEUE_STATUSES
    ]
    open_items.sort(key=_priority_sort_key)

    stalled_items = [
        item
        for item in open_items
        if item.is_repeated_unactioned
        or item.is_unacknowledged_alert
        or item.is_overdue
        or item.is_stale_in_progress
    ]

    notices = list(
        db.scalars(
            select(OfficialAccountabilityNotice)
            .options(
                joinedload(OfficialAccountabilityNotice.official),
                joinedload(OfficialAccountabilityNotice.issued_by),
                joinedload(OfficialAccountabilityNotice.complaint),
                joinedload(OfficialAccountabilityNotice.jurisdiction),
            )
            .where(OfficialAccountabilityNotice.official_id == official_id)
            .order_by(OfficialAccountabilityNotice.created_at.desc())
        )
        .unique()
        .all()
    )

    return OfficialScorecardResponse(
        accountability=_to_accountability_summary(match),
        stalled_and_repeated_complaints=stalled_items,
        all_open_complaints=open_items,
        notices=[_to_notice_item(n) for n in notices],
    )


def issue_official_notice(
    db: Session,
    actor: User,
    official_id: UUID,
    payload: IssueNoticeRequest,
) -> OfficialNoticeItem:
    """Issue a formal warning / show-cause notice against a non-responsive official."""
    records = compute_official_accountability(db=db, actor=actor)
    match = next((r for r in records if r.official.id == official_id), None)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Official account not found in your jurisdiction",
        )

    complaint: Complaint | None = None
    if payload.complaint_id is not None:
        complaint = db.get(Complaint, payload.complaint_id)
        if complaint is None or complaint.status not in ADMIN_VISIBLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced complaint not found",
            )

    jur_id = payload.jurisdiction_id or (
        complaint.jurisdiction_id if complaint else match.official.jurisdiction_id
    )
    if jur_id is not None and db.get(Jurisdiction, jur_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced jurisdiction not found",
        )

    now = datetime.now(UTC)
    notice = OfficialAccountabilityNotice(
        official_id=match.official.id,
        issued_by_id=actor.id,
        complaint_id=complaint.id if complaint else None,
        jurisdiction_id=jur_id,
        notice_type=payload.notice_type,
        status=NoticeStatus.OPEN,
        reason=payload.reason,
        repeated_complaint_count_snapshot=match.ignored_repeated_complaints_count,
        created_at=now,
    )
    db.add(notice)

    if complaint is not None:
        db.add(
            ComplaintEvent(
                complaint_id=complaint.id,
                actor_user_id=actor.id,
                actor_role=actor.role.value,
                event_type="notice_issued",
                title=f"Supervisory {payload.notice_type.value.replace('_', ' ').title()} Issued",
                description=f"{actor.full_name} issued {payload.notice_type.value} to {match.official.full_name}: {payload.reason}",
                from_status=complaint.status.value,
                to_status=complaint.status.value,
                officer_tier=complaint.assigned_officer_tier,
                created_at=now,
            )
        )

    db.commit()
    loaded = db.scalar(
        select(OfficialAccountabilityNotice)
        .options(
            joinedload(OfficialAccountabilityNotice.official),
            joinedload(OfficialAccountabilityNotice.issued_by),
            joinedload(OfficialAccountabilityNotice.complaint),
            joinedload(OfficialAccountabilityNotice.jurisdiction),
        )
        .where(OfficialAccountabilityNotice.id == notice.id)
    )
    assert loaded is not None
    return _to_notice_item(loaded)


def list_notices(
    db: Session,
    actor: User,
    official_id: UUID | None = None,
    status_filter: NoticeStatus | None = None,
) -> list[OfficialNoticeItem]:
    """List accountability notices (scoped strictly to self for regular officials)."""
    stmt = (
        select(OfficialAccountabilityNotice)
        .options(
            joinedload(OfficialAccountabilityNotice.official),
            joinedload(OfficialAccountabilityNotice.issued_by),
            joinedload(OfficialAccountabilityNotice.complaint),
            joinedload(OfficialAccountabilityNotice.jurisdiction),
        )
        .order_by(OfficialAccountabilityNotice.created_at.desc())
    )

    if actor.role == UserRole.OFFICIAL:
        stmt = stmt.where(OfficialAccountabilityNotice.official_id == actor.id)
    elif official_id is not None:
        stmt = stmt.where(OfficialAccountabilityNotice.official_id == official_id)

    if status_filter is not None:
        stmt = stmt.where(OfficialAccountabilityNotice.status == status_filter)

    rows = list(db.scalars(stmt).unique().all())
    return [_to_notice_item(r) for r in rows]


def respond_to_notice(
    db: Session,
    actor: User,
    notice_id: UUID,
    payload: RespondNoticeRequest,
) -> OfficialNoticeItem:
    """Allow the flagged official to record an action response on an open notice."""
    notice = db.scalar(
        select(OfficialAccountabilityNotice)
        .options(
            joinedload(OfficialAccountabilityNotice.official),
            joinedload(OfficialAccountabilityNotice.issued_by),
            joinedload(OfficialAccountabilityNotice.complaint),
            joinedload(OfficialAccountabilityNotice.jurisdiction),
        )
        .where(OfficialAccountabilityNotice.id == notice_id)
    )
    if notice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Accountability notice not found",
        )
    if notice.official_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the targeted official can respond to this notice",
        )
    if notice.status == NoticeStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Notice has already been resolved",
        )

    now = datetime.now(UTC)
    notice.official_response = payload.response
    notice.responded_at = now
    notice.status = NoticeStatus.RESPONDED
    db.commit()
    db.refresh(notice)
    return _to_notice_item(notice)


def resolve_notice(
    db: Session,
    actor: User,
    notice_id: UUID,
) -> OfficialNoticeItem:
    """Allow the main authority to mark an accountability notice resolved."""
    notice = db.scalar(
        select(OfficialAccountabilityNotice)
        .options(
            joinedload(OfficialAccountabilityNotice.official),
            joinedload(OfficialAccountabilityNotice.issued_by),
            joinedload(OfficialAccountabilityNotice.complaint),
            joinedload(OfficialAccountabilityNotice.jurisdiction),
        )
        .where(OfficialAccountabilityNotice.id == notice_id)
    )
    if notice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Accountability notice not found",
        )

    notice.status = NoticeStatus.RESOLVED
    notice.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(notice)
    return _to_notice_item(notice)


def _to_official_account_response(user: User) -> OfficialAccountResponse:
    return OfficialAccountResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        designation=user.designation,
        authority_id=user.authority_id,
        authority_name=user.authority.name if user.authority else None,
        jurisdiction_id=user.jurisdiction_id,
        jurisdiction_name=user.jurisdiction.name if user.jurisdiction else None,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def list_official_accounts(
    db: Session,
    actor: User,
) -> list[OfficialAccountResponse]:
    """List all government official and authority admin accounts in scope."""
    stmt = (
        select(User)
        .options(joinedload(User.authority), joinedload(User.jurisdiction))
        .where(User.role.in_([UserRole.OFFICIAL, UserRole.AUTHORITY_ADMIN]))
        .order_by(User.role.desc(), User.full_name.asc())
    )
    users = list(db.scalars(stmt).unique().all())
    allowed_jur = (
        get_jurisdiction_subtree_ids(db, actor.jurisdiction_id)
        if actor.jurisdiction_id
        else None
    )
    return [
        _to_official_account_response(u)
        for u in users
        if allowed_jur is None
        or u.jurisdiction_id is None
        or u.jurisdiction_id in allowed_jur
    ]


def create_official_account(
    db: Session,
    payload: OfficialCreateRequest,
) -> OfficialAccountResponse:
    """Provision a new government official or main authority account."""
    email_norm = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email_norm)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    if payload.authority_id is not None and db.get(Authority, payload.authority_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authority not found",
        )
    if (
        payload.jurisdiction_id is not None
        and db.get(Jurisdiction, payload.jurisdiction_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jurisdiction not found",
        )

    user = User(
        full_name=payload.full_name,
        email=email_norm,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        designation=payload.designation,
        authority_id=payload.authority_id,
        jurisdiction_id=payload.jurisdiction_id,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc

    loaded = db.scalar(
        select(User)
        .options(joinedload(User.authority), joinedload(User.jurisdiction))
        .where(User.id == user.id)
    )
    assert loaded is not None
    return _to_official_account_response(loaded)


def update_official_account(
    db: Session,
    actor: User,
    user_id: UUID,
    payload: OfficialUpdateRequest,
) -> OfficialAccountResponse:
    """Update designation, authority wing, jurisdiction scope, or active status of an official."""
    user = db.scalar(
        select(User)
        .options(joinedload(User.authority), joinedload(User.jurisdiction))
        .where(User.id == user_id)
    )
    if user is None or user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Official account not found",
        )

    if user.id == actor.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own active authority session",
        )

    update_data = payload.model_dump(exclude_unset=True)
    if (
        "authority_id" in update_data
        and update_data["authority_id"] is not None
        and db.get(Authority, update_data["authority_id"]) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authority not found",
        )
    if (
        "jurisdiction_id" in update_data
        and update_data["jurisdiction_id"] is not None
        and db.get(Jurisdiction, update_data["jurisdiction_id"]) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jurisdiction not found",
        )

    for field, val in update_data.items():
        setattr(user, field, val)

    db.commit()
    db.expire(user)
    loaded = db.scalar(
        select(User)
        .execution_options(populate_existing=True)
        .options(joinedload(User.authority), joinedload(User.jurisdiction))
        .where(User.id == user.id)
    )
    assert loaded is not None
    return _to_official_account_response(loaded)


