"""Schemas for submission dispatch, live grievance tracking, and 181 reminders."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.complaints.models import ComplaintStatus


class TimelineEvent(BaseModel):
    """An event in the grievance resolution lifecycle."""

    event_type: str
    title: str
    description: str
    timestamp: datetime
    officer_tier: str | None = None


class DispatchReceipt(BaseModel):
    """Formal acknowledgement receipt from the government submission gateway."""

    complaint_id: UUID
    external_grievance_id: str
    channel_name: str
    authority_name: str
    submitted_at: datetime
    expected_completion_date: datetime
    expected_resolution_days: int
    assigned_officer_tier: str
    acknowledgement_message: str


class GrievanceTrackingResponse(BaseModel):
    """Detailed live tracking metrics for an officially registered grievance."""

    model_config = ConfigDict(from_attributes=True)

    complaint_id: UUID
    case_id: UUID
    external_grievance_id: str | None
    status: ComplaintStatus
    category: str | None
    location_address: str | None
    location_ward: str | None
    authority_name: str | None = None
    channel_name: str | None = None
    submitted_at: datetime | None = None
    expected_completion_date: datetime | None = None
    expected_resolution_days: int | None = None
    days_elapsed: int = 0
    days_remaining: int = 0
    is_overdue: bool = False
    days_overdue: int = 0
    escalation_level: int = 0
    reminder_count: int = 0
    assigned_officer_tier: str | None = None
    timeline: list[TimelineEvent] = []


class ReminderRequest(BaseModel):
    """Citizen request to lodge an official reminder / escalation under 181."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    reason: str | None = Field(default=None, max_length=500)


class ReminderResponse(BaseModel):
    """Acknowledgement of formal reminder registration and appellate escalation."""

    complaint_id: UUID
    external_grievance_id: str
    reminder_count: int
    escalation_level: int
    escalated_at: datetime
    previous_officer_tier: str
    new_officer_tier: str
    acknowledgement_message: str
