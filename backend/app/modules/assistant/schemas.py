"""Schemas for citizen AI assistant conversations, extraction, and draft summaries."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.complaints.models import ComplaintStatus
from app.modules.knowledge.schemas import SourceCitation


class ChatTurnRequest(BaseModel):
    """Citizen turn input in a case conversation."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    message: str = Field(min_length=1, max_length=5000)
    language: str = Field(default="en", max_length=10)
    offer_proof: bool = False


class StructuredFieldItem(BaseModel):
    """Category-specific structured slot presented to citizen and portal adapter."""

    key: str
    label: str
    value: str


class ComplaintDraftSummary(BaseModel):
    """Structured summary of a prepared or updated complaint draft."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    category: str | None
    status: ComplaintStatus
    location_address: str | None
    location_ward: str | None
    authority_name: str | None = None
    channel_name: str | None = None
    expected_resolution_days: int | None = None
    is_complete: bool
    missing_fields: list[str] = []
    structured_fields: list[StructuredFieldItem] = []
    draft_description: str | None = None
    payload_checksum_sha256: str | None = None
    assigned_officer_tier: str | None = None
    first_appellate_authority: str | None = None


class ChatTurnResponse(BaseModel):
    """Assistant output containing grounded reply, citations, and draft summary."""

    reply: str
    intent: str
    next_step: str | None = None
    citations: list[SourceCitation] = []
    complaint_draft: ComplaintDraftSummary | None = None
    action_required: str
