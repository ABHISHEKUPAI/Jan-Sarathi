"""Deterministic Area Resolution and Priority Scoring Engine for JanSarathi Admin."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.jurisdiction.models import Jurisdiction, JurisdictionLevel

ADMIN_VISIBLE_STATUSES: tuple[ComplaintStatus, ...] = (
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.ACKNOWLEDGED,
    ComplaintStatus.IN_PROGRESS,
    ComplaintStatus.RESOLVED,
    ComplaintStatus.CLOSED,
    ComplaintStatus.REJECTED,
)

ACTIVE_QUEUE_STATUSES: tuple[ComplaintStatus, ...] = (
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.ACKNOWLEDGED,
    ComplaintStatus.IN_PROGRESS,
)

CATEGORY_BASE_URGENCY: dict[str, int] = {
    "sanitation_garbage": 15,
    "drainage_waterlogging": 12,
    "street_lighting": 9,
    "road_defects": 6,
}

HAZARD_KEYWORDS: tuple[str, ...] = (
    "sparking",
    "live wire",
    "electric shock",
    "short circuit",
    "open manhole",
    "deep pothole",
    "accident",
    "school",
    "hospital",
    "dead animal",
    "flooding",
    "sewage overflow",
    "blocked road",
    "करंट",
    "दुर्घटना",
    "खतरनाक",
    "स्कूल",
    "अस्पताल",
    "मृत पशु",
    "जलभराव",
    "गहरा गड्ढा",
    "खुला मैनहोल",
)


@dataclass(frozen=True)
class PriorityFactor:
    key: str
    label: str
    points: int


@dataclass(frozen=True)
class AreaContext:
    area_key: str
    area_name: str
    zone_id: UUID | None
    zone_name: str
    ward_id: UUID | None
    ward_name: str | None


@dataclass
class PriorityScoreResult:
    effective_score: int
    automated_score: int
    priority_band: str
    is_manual_override: bool
    repeat_area_count: int
    is_overdue: bool
    days_overdue: int
    days_elapsed: int
    days_remaining: int
    hours_since_submission: float
    hours_since_last_action: float
    is_unacknowledged_alert: bool
    is_stale_in_progress: bool
    is_repeated_unactioned: bool
    factors: list[PriorityFactor] = field(default_factory=list)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def build_jurisdiction_lookup(db: Session) -> dict[UUID, Jurisdiction]:
    """Load all jurisdictions keyed by UUID to prevent N+1 parent traversal."""
    rows = db.scalars(select(Jurisdiction)).all()
    return {row.id: row for row in rows}


def resolve_complaint_area(
    complaint: Complaint,
    jur_lookup: dict[UUID, Jurisdiction],
) -> AreaContext:
    """Resolve Ward and Zone labels for a complaint using Jurisdiction tree + fallback text."""
    ward_id: UUID | None = None
    ward_name: str | None = complaint.location_ward
    zone_id: UUID | None = None
    zone_name = "Other / Unmapped Zone"

    curr = jur_lookup.get(complaint.jurisdiction_id) if complaint.jurisdiction_id else None
    while curr is not None:
        if curr.level == JurisdictionLevel.WARD and ward_id is None:
            ward_id = curr.id
            ward_name = curr.name
        elif curr.level == JurisdictionLevel.ZONE and zone_id is None:
            zone_id = curr.id
            zone_name = curr.name
        curr = jur_lookup.get(curr.parent_id) if curr.parent_id else None

    if ward_id is not None:
        area_key = f"ward:{ward_id}"
        area_name = ward_name or "Ward"
    elif zone_id is not None:
        area_key = f"zone:{zone_id}"
        area_name = zone_name
    elif complaint.location_ward:
        norm = complaint.location_ward.strip().lower()
        area_key = f"text_ward:{norm}"
        area_name = complaint.location_ward.strip()
    else:
        area_key = "unmapped"
        area_name = "Unspecified Ward"

    return AreaContext(
        area_key=area_key,
        area_name=area_name,
        zone_id=zone_id,
        zone_name=zone_name,
        ward_id=ward_id,
        ward_name=ward_name,
    )


def compute_area_category_repeats(
    complaints: Sequence[Complaint],
    jur_lookup: dict[UUID, Jurisdiction],
) -> dict[tuple[str, str], int]:
    """Count non-rejected visible complaints per (area_key, category) cluster."""
    counts: Counter[tuple[str, str]] = Counter()
    for comp in complaints:
        if comp.status == ComplaintStatus.REJECTED:
            continue
        area = resolve_complaint_area(comp, jur_lookup)
        cat = (comp.category or "general").lower()
        counts[(area.area_key, cat)] += 1
    return dict(counts)


def _priority_band_for_score(score: int) -> str:
    if score >= 70:
        return "CRITICAL"
    if score >= 45:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def compute_priority_score(
    complaint: Complaint,
    repeat_area_count: int = 1,
    now: datetime | None = None,
) -> PriorityScoreResult:
    """Compute explainable deterministic priority score and inaction flags for a complaint."""
    now_utc = _as_utc(now) or datetime.now(UTC)
    submitted_at = _as_utc(complaint.submitted_at) or _as_utc(complaint.created_at) or now_utc
    expected_completion = _as_utc(complaint.expected_completion_date)
    acknowledged_at = _as_utc(complaint.acknowledged_at)
    last_action_at = _as_utc(complaint.last_official_action_at) or acknowledged_at

    is_active = complaint.status in ACTIVE_QUEUE_STATUSES

    hours_since_submission = max(0.0, (now_utc - submitted_at).total_seconds() / 3600.0)
    hours_since_last_action = (
        max(0.0, (now_utc - last_action_at).total_seconds() / 3600.0)
        if last_action_at
        else hours_since_submission
    )

    days_elapsed = max(0, (now_utc - submitted_at).days)
    days_remaining = 0
    days_overdue = 0
    is_overdue = False

    if expected_completion:
        if is_active and now_utc > expected_completion:
            is_overdue = True
            days_overdue = max(1, int((now_utc - expected_completion).total_seconds() // 86400) + 1)
        elif now_utc <= expected_completion:
            days_remaining = max(0, (expected_completion - now_utc).days)

    is_unacknowledged_alert = bool(
        is_active and acknowledged_at is None and hours_since_submission >= 24.0
    )
    is_stale_in_progress = bool(
        is_active
        and complaint.status in (ComplaintStatus.ACKNOWLEDGED, ComplaintStatus.IN_PROGRESS)
        and hours_since_last_action >= 48.0
    )

    has_repeated_signal = (
        complaint.reminder_count >= 1
        or complaint.escalation_level >= 1
        or repeat_area_count >= 2
    )
    is_repeated_unactioned = bool(
        is_active
        and has_repeated_signal
        and (acknowledged_at is None or is_overdue or is_stale_in_progress)
    )

    factors: list[PriorityFactor] = []

    # 1. Category SLA sensitivity
    base_pts = CATEGORY_BASE_URGENCY.get(complaint.category or "", 6)
    factors.append(PriorityFactor("category_sla", "Category SLA baseline", base_pts))

    # 2. SLA Breach / Deadline pressure
    if is_active and expected_completion:
        if is_overdue:
            breach_pts = 25 + min(25, days_overdue * 4)
            factors.append(
                PriorityFactor(
                    "sla_breached",
                    f"SLA breached ({days_overdue}d overdue)",
                    breach_pts,
                )
            )
        else:
            remaining_hours = (expected_completion - now_utc).total_seconds() / 3600.0
            if remaining_hours <= 12.0:
                factors.append(PriorityFactor("sla_imminent", "SLA expires within 12h", 18))
            elif remaining_hours <= 24.0:
                factors.append(PriorityFactor("sla_imminent", "SLA expires within 24h", 14))

    # 3. 181 Escalation & Citizen Reminders
    if complaint.escalation_level > 0:
        esc_pts = min(30, complaint.escalation_level * 15)
        factors.append(
            PriorityFactor(
                "escalation_tier",
                f"Appellate escalation level {complaint.escalation_level}",
                esc_pts,
            )
        )
    if complaint.reminder_count > 0:
        rem_pts = min(15, complaint.reminder_count * 5)
        factors.append(
            PriorityFactor(
                "citizen_reminders",
                f"{complaint.reminder_count} formal 181 reminder(s)",
                rem_pts,
            )
        )

    # 4. Chronic / Repeated Area-Category Cluster
    if repeat_area_count >= 2:
        cluster_pts = min(24, (repeat_area_count - 1) * 6)
        factors.append(
            PriorityFactor(
                "area_repeat_cluster",
                f"{repeat_area_count} repeated reports in same area & category",
                cluster_pts,
            )
        )

    # 5. Official Inaction / Staleness boost
    if is_active and acknowledged_at is None:
        if hours_since_submission >= 48.0:
            factors.append(
                PriorityFactor("unacknowledged_48h", "No official action for 48h+", 15)
            )
        elif hours_since_submission >= 24.0:
            factors.append(
                PriorityFactor("unacknowledged_24h", "No official action for 24h+", 10)
            )
    elif is_stale_in_progress:
        factors.append(PriorityFactor("stale_work", "No official update for 48h+", 8))

    # 6. Verified CV Evidence & GPS
    if complaint.evidence_verified:
        conf = min(1.0, max(0.3, complaint.evidence_confidence or 0.7))
        ev_pts = round(10 * conf)
        factors.append(
            PriorityFactor("cv_evidence", "OpenCV-verified defect photo", ev_pts)
        )
    elif complaint.has_evidence:
        factors.append(PriorityFactor("photo_attached", "Photo evidence attached", 4))

    if complaint.gps_latitude is not None and complaint.gps_longitude is not None:
        factors.append(PriorityFactor("exif_gps", "EXIF GPS coordinates verified", 3))

    # 7. Public safety / hazard keyword signal
    combined_text = f"{complaint.description_original or ''} {complaint.description_draft or ''}".lower()
    if any(kw in combined_text for kw in HAZARD_KEYWORDS):
        factors.append(PriorityFactor("safety_hazard", "Public safety / hazard indicator", 12))

    # 8. Reopened after closure
    if complaint.reopened_count > 0:
        reopen_pts = min(20, complaint.reopened_count * 10)
        factors.append(
            PriorityFactor(
                "reopened",
                f"Reopened {complaint.reopened_count} time(s) after closure",
                reopen_pts,
            )
        )

    # 9. Community Upvotes
    upvote_count = int(getattr(complaint, "upvote_count", 0) or 0)
    if upvote_count > 0:
        upvote_pts = min(25, upvote_count * 3)
        factors.append(
            PriorityFactor(
                "community_upvotes",
                f"{upvote_count} community upvote(s)",
                upvote_pts,
            )
        )

    automated_score = sum(f.points for f in factors)

    if complaint.priority_override is not None:
        effective_score = complaint.priority_override
        is_manual_override = True
    else:
        effective_score = automated_score if is_active else 0
        is_manual_override = False

    return PriorityScoreResult(
        effective_score=effective_score,
        automated_score=automated_score,
        priority_band=_priority_band_for_score(effective_score),
        is_manual_override=is_manual_override,
        repeat_area_count=repeat_area_count,
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        days_elapsed=days_elapsed,
        days_remaining=days_remaining,
        hours_since_submission=round(hours_since_submission, 1),
        hours_since_last_action=round(hours_since_last_action, 1),
        is_unacknowledged_alert=is_unacknowledged_alert,
        is_stale_in_progress=is_stale_in_progress,
        is_repeated_unactioned=is_repeated_unactioned,
        factors=factors,
    )
