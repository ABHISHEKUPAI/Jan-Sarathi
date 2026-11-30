from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.complaints.models import ComplaintStatus


class ComplaintCreate(BaseModel):
    """Schema for creating a new complaint draft linked to a case."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    case_id: UUID
    category: str | None = Field(default=None, max_length=100)
    description_original: str = Field(min_length=1, max_length=5000)
    description_draft: str | None = Field(default=None, max_length=5000)
    language_code: str = Field(default="hi", min_length=2, max_length=10)
    location_address: str | None = Field(default=None, max_length=500)
    location_ward: str | None = Field(default=None, max_length=100)


class ComplaintUpdate(BaseModel):
    """Schema for updating an existing complaint draft before approval."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    category: str | None = Field(default=None, max_length=100)
    description_draft: str | None = Field(default=None, max_length=5000)
    location_address: str | None = Field(default=None, max_length=500)
    location_ward: str | None = Field(default=None, max_length=100)


class ComplaintApprove(BaseModel):
    """Schema for citizen approval of a complaint draft."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    notes: str | None = Field(default=None, max_length=500)


class ComplaintResponse(BaseModel):
    """Schema for returning structured complaint information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    user_id: UUID
    category: str | None
    description_original: str
    description_draft: str | None
    language_code: str
    location_address: str | None
    location_ward: str | None
    structured_payload: dict[str, Any] | None = None
    authority_id: UUID | None = None
    channel_id: UUID | None = None
    jurisdiction_id: UUID | None = None
    assigned_official_id: UUID | None = None
    status: ComplaintStatus
    approved_at: datetime | None
    payload_checksum_sha256: str | None = None
    external_grievance_id: str | None = None
    submitted_at: datetime | None = None
    expected_resolution_days: int | None = None
    expected_completion_date: datetime | None = None
    escalation_level: int = 0
    escalated_at: datetime | None = None
    reminder_count: int = 0
    assigned_officer_tier: str | None = None
    has_evidence: bool = False
    evidence_verified: bool = False
    evidence_confidence: float | None = None
    gps_latitude: float | None = None
    gps_longitude: float | None = None
    assigned_at: datetime | None = None
    acknowledged_at: datetime | None = None
    last_official_action_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    reopened_count: int = 0
    priority_override: int | None = None
    priority_override_reason: str | None = None
    upvote_count: int = 0
    share_token: str | None = None
    created_at: datetime
    updated_at: datetime


class SharedComplaintResponse(BaseModel):
    """Sanitized public view of a shared submitted complaint for community upvoting."""

    id: UUID
    category: str | None = None
    description: str
    location_address: str | None = None
    location_ward: str | None = None
    status: ComplaintStatus
    external_grievance_id: str | None = None
    has_evidence: bool = False
    evidence_verified: bool = False
    upvote_count: int = 0
    has_upvoted: bool = False
    is_owner: bool = False
    share_token: str
    submitted_at: datetime | None = None
    created_at: datetime


class ShareLinkResponse(BaseModel):
    """Returned when generating or retrieving a share token for a complaint."""

    complaint_id: UUID
    share_token: str


class UpvoteToggleResponse(BaseModel):
    """Returned after toggling an upvote on a complaint."""

    complaint_id: UUID
    upvote_count: int
    has_upvoted: bool
