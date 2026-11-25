"""Pydantic schemas for government official console, area priority, and accountability."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.complaints.models import ComplaintStatus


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
    has_evidence: bool = False
    evidence_verified: bool = False
    evidence_confidence: float | None = None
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
