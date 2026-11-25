"""Service layer for government official queue, area priority overview, and resolution actions."""

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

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
    AdminComplaintDetailResponse,
    AdminComplaintEventItem,
    AdminComplaintItem,
    AdminComplaintQueueResponse,
    AdminOverviewMetrics,
    AreaPriorityOverviewResponse,
    AreaPrioritySummary,
    PriorityFactorSchema,
)
from app.modules.auth.models import User, UserRole
from app.modules.complaints.models import Complaint, ComplaintEvent, ComplaintStatus
from app.modules.jurisdiction.models import Jurisdiction, JurisdictionLevel
from app.modules.jurisdiction.service import get_jurisdiction_subtree_ids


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
        has_evidence=complaint.has_evidence,
        evidence_verified=complaint.evidence_verified,
        evidence_confidence=complaint.evidence_confidence,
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
