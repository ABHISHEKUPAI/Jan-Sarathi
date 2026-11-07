from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.jurisdiction.models import ChannelType, JurisdictionLevel


class RoutingStatus(str, Enum):
    RESOLVED = "resolved"
    UNSUPPORTED = "unsupported"
    AMBIGUOUS = "ambiguous"


class CategoryInfo(BaseModel):
    """Metadata describing a supported civic complaint category."""

    key: str
    name_en: str
    name_hi: str
    description: str
    expected_days: int
    required_fields: list[str]


class AuthorityInfo(BaseModel):
    """Information about a responsible government authority."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    name_hi: str | None = None
    department: str | None = None
    official_portal_url: str | None = None
    helpline_phone: str | None = None
    citizen_charter_url: str | None = None


class ChannelInfo(BaseModel):
    """Information about an approved complaint submission channel."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    channel_type: ChannelType
    url: str | None = None
    phone: str | None = None
    requires_otp: bool = False
    requires_captcha: bool = False


class RoutingRequest(BaseModel):
    """Request payload for resolving the responsible authority."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    category: str = Field(min_length=1, max_length=100)
    state: str = Field(default="Rajasthan", max_length=100)
    district: str = Field(default="Jaipur", max_length=100)
    zone: str | None = Field(default=None, max_length=100)
    ward: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)


class RoutingResponse(BaseModel):
    """Deterministic routing result backed by verified government registry."""

    status: RoutingStatus
    category: str
    authority: AuthorityInfo | None = None
    channel: ChannelInfo | None = None
    expected_resolution_days: int | None = None
    required_fields: list[str] = Field(default_factory=list)
    source_reference: str | None = None
    jurisdiction_name: str | None = None
    reason: str | None = None


class JurisdictionTreeItem(BaseModel):
    """Representation of a tier in the geographic hierarchy."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    name_hi: str | None = None
    level: JurisdictionLevel
    state_code: str
    district_code: str | None = None
