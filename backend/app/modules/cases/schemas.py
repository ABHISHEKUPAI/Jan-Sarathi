
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.cases.models import CaseStatus


class CaseCreate(BaseModel):
    """Schema for creating a new citizen case."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    title: str = Field(
        default="New Citizen Inquiry",
        min_length=1,
        max_length=200,
    )

    service_type: str = Field(
        default="Municipal Grievance",
        min_length=1,
        max_length=80,
    )

    description: str | None = None

class CaseUpdate(BaseModel):
    """Schema for partially updating an existing case."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    service_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
    )

    description: str | None = None

    status: CaseStatus | None = None

class CaseResponse(BaseModel):
    """Schema for returning case information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID | None = None
    title: str
    service_type: str
    description: str | None
    status: CaseStatus
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    """Schema for creating a message."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    content: str = Field(
        min_length=1,
    )

class MessageResponse(BaseModel):
    """Schema for returning message information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    content: str
    created_at: datetime


class CaseApprovalRequest(BaseModel):
    """Schema for human-in-the-loop explicit citizen approval."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    payload_checksum_sha256: str = Field(
        ...,
        min_length=64,
        max_length=64,
        description="Canonical SHA-256 hash of the formulated complaint presented to the citizen",
    )
    notes: str | None = Field(
        default=None,
        max_length=500,
        description="Optional citizen remarks or consent acknowledgement",
    )


class CaseApprovalResponse(BaseModel):
    """Schema for returning case approval and dispatch outcome."""

    case_id: UUID
    complaint_id: UUID | None
    status: str
    approved: bool
    payload_checksum_sha256: str
    external_grievance_id: str | None
    reply_message: str
