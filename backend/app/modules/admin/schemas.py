"""Pydantic schemas for government official console, area priority, and accountability."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.auth.models import UserRole
from app.modules.complaints.models import ComplaintStatus, NoticeStatus, NoticeType


class PriorityFactorSchema(BaseModel):
    key: str
    label: str
    points: int


class AdminComplaintItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    external_grievance_id: str | None = None
    status: ComplaintStatus
    category: str | None = None
    location_address: str | None = None
    location_ward: str | None = None
    area_key: str
    area_name: str
    zone_id: UUID | None = None
    zone_name: str
    ward_id: UUID | None = None
    ward_name: str | None = None
    authority_id: UUID | None = None
    authority_name: str | None = None
    channel_name: str | None = None
    assigned_official_id: UUID | None = None
    assigned_official_name: str | None = None
    assigned_official_email: str | None = None
    assigned_official_designation: str | None = None
    assigned_officer_tier: str | None = None
    submitted_at: datetime | None = None
    expected_resolution_days: int | None = None
    expected_completion_date: datetime | None = None
    acknowledged_at: datetime | None = None
    last_official_action_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    escalation_level: int = 0
    reminder_count: int = 0
    reopened_count: int = 0
    auto_escalated: bool = False
    auto_refiled_count: int = 0
    refiled_grievance_id: str | None = None
    next_auto_escalation_at: datetime | None = None
    has_evidence: bool = False
    evidence_verified: bool = False
    evidence_confidence: float | None = None
    upvote_count: int = 0
    gps_latitude: float | None = None
    gps_longitude: float | None = None
    priority_score: int
    automated_priority_score: int
    priority_band: str
    is_manual_override: bool = False
    priority_override_reason: str | None = None
    repeat_area_count: int = 1
    is_overdue: bool = False
    days_overdue: int = 0
    days_remaining: int = 0
    hours_since_submission: float = 0.0
    is_unacknowledged_alert: bool = False
    is_stale_in_progress: bool = False
    is_repeated_unactioned: bool = False
    priority_factors: list[PriorityFactorSchema] = Field(default_factory=list)


class AdminComplaintEventItem(BaseModel):
    id: UUID
    event_type: str
    title: str
    description: str
    from_status: str | None = None
    to_status: str | None = None
    officer_tier: str | None = None
    actor_role: str | None = None
    actor_name: str | None = None
    created_at: datetime


class AdminComplaintDetailResponse(AdminComplaintItem):
    description_original: str
    description_draft: str | None = None
    citizen_name: str | None = None
    citizen_email: str | None = None
    events: list[AdminComplaintEventItem] = Field(default_factory=list)


class AdminComplaintQueueResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminComplaintItem]


class AdminOverviewMetrics(BaseModel):
    total_visible: int
    open_count: int
    critical_count: int
    high_count: int
    breached_count: int
    unacknowledged_count: int
    repeated_unactioned_count: int
    resolved_count: int


class AreaPrioritySummary(BaseModel):
    area_key: str
    area_name: str
    zone_id: UUID | None = None
    zone_name: str
    ward_id: UUID | None = None
    open_count: int
    critical_count: int
    high_count: int
    breached_count: int
    unacknowledged_count: int
    repeated_unactioned_count: int
    total_reminders: int
    max_priority_score: int
    avg_priority_score: float
    top_category: str | None = None
    top_issues: list[AdminComplaintItem] = Field(default_factory=list)


class AreaPriorityOverviewResponse(BaseModel):
    group_by: Literal["ward", "zone"]
    overview: AdminOverviewMetrics
    areas: list[AreaPrioritySummary]


class AdminStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    status: ComplaintStatus
    notes: str | None = Field(default=None, max_length=2000)


class AdminReassignRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    assigned_official_id: UUID | None = None
    authority_id: UUID | None = None
    assigned_officer_tier: str | None = Field(default=None, max_length=150)
    reason: str = Field(min_length=5, max_length=500)


class AdminPriorityOverrideRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    priority_override: int | None = Field(default=None, ge=0, le=200)
    reason: str = Field(min_length=5, max_length=500)


class OfficialAccountabilitySummary(BaseModel):
    official_id: UUID
    full_name: str
    email: EmailStr
    designation: str | None = None
    is_active: bool
    authority_id: UUID | None = None
    authority_name: str | None = None
    jurisdiction_id: UUID | None = None
    jurisdiction_name: str | None = None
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
    avg_first_response_hours: float | None = None
    avg_resolution_hours: float | None = None
    open_notices_count: int
    total_notices_count: int
    inaction_risk_score: int
    risk_status: str
    risk_reasons: list[str] = Field(default_factory=list)


class AccountabilityWatchlistSummary(BaseModel):
    total_officials: int
    non_responsive_count: int
    at_risk_count: int
    on_track_count: int
    total_ignored_repeated_complaints: int
    open_notices_count: int


class AccountabilityWatchlistResponse(BaseModel):
    summary: AccountabilityWatchlistSummary
    officials: list[OfficialAccountabilitySummary]


class OfficialNoticeItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    official_id: UUID
    official_name: str | None = None
    official_email: str | None = None
    official_designation: str | None = None
    issued_by_id: UUID | None = None
    issued_by_name: str | None = None
    complaint_id: UUID | None = None
    external_grievance_id: str | None = None
    jurisdiction_id: UUID | None = None
    jurisdiction_name: str | None = None
    notice_type: NoticeType
    status: NoticeStatus
    reason: str
    repeated_complaint_count_snapshot: int
    official_response: str | None = None
    responded_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class OfficialScorecardResponse(BaseModel):
    accountability: OfficialAccountabilitySummary
    stalled_and_repeated_complaints: list[AdminComplaintItem]
    all_open_complaints: list[AdminComplaintItem]
    notices: list[OfficialNoticeItem]


class IssueNoticeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    notice_type: NoticeType = NoticeType.SHOW_CAUSE
    complaint_id: UUID | None = None
    jurisdiction_id: UUID | None = None
    reason: str = Field(min_length=5, max_length=2000)


class RespondNoticeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    response: str = Field(min_length=5, max_length=2000)


class OfficialAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: EmailStr
    role: UserRole
    designation: str | None = None
    authority_id: UUID | None = None
    authority_name: str | None = None
    jurisdiction_id: UUID | None = None
    jurisdiction_name: str | None = None
    is_active: bool
    created_at: datetime


class OfficialCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal[UserRole.OFFICIAL, UserRole.AUTHORITY_ADMIN] = UserRole.OFFICIAL
    designation: str = Field(min_length=2, max_length=150)
    authority_id: UUID | None = None
    jurisdiction_id: UUID | None = None


class OfficialUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    designation: str | None = Field(default=None, min_length=2, max_length=150)
    role: Literal[UserRole.OFFICIAL, UserRole.AUTHORITY_ADMIN] | None = None
    authority_id: UUID | None = None
    jurisdiction_id: UUID | None = None
    is_active: bool | None = None
