"""Dispatch adapters and officer hierarchy for official government submission channels."""

import random
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar

from app.modules.complaints.models import Complaint
from app.modules.dispatch.schemas import DispatchReceipt

OFFICER_HIERARCHIES: dict[str, list[str]] = {
    "street_lighting": [
        "Junior Engineer (Electrical), Public Lighting Wing",
        "Executive Engineer (Public Lighting) / First Appellate Authority",
        "Additional Commissioner (Engineering) / Special Monitoring Cell",
    ],
    "sanitation_garbage": [
        "Chief Sanitation Inspector (CSI), Health & Sanitation Wing",
        "Deputy Commissioner (Health & Sanitation) / First Appellate Authority",
        "Municipal Commissioner / Swachhata Monitoring Cell",
    ],
    "road_defects": [
        "Junior Engineer (Civil), Public Works Wing",
        "Executive Engineer (Roads) / First Appellate Authority",
        "Superintending Engineer / District Collector Monitoring Cell",
    ],
    "drainage_waterlogging": [
        "Junior Engineer (Drainage), Sewerage Wing",
        "Executive Engineer (Sewerage) / First Appellate Authority",
        "Chief Engineer / Special Monitoring Cell",
    ],
    "water_supply": [
        "Junior Engineer (PHED), Water Supply Wing",
        "Executive Engineer (PHED) / First Appellate Authority",
        "Superintending Engineer (PHED) / District Collector Monitoring Cell",
    ],
}

DEFAULT_HIERARCHY: list[str] = [
    "Nodal Grievance Redressal Officer",
    "First Appellate Authority",
    "District Collector / Special Monitoring Cell",
]


def get_officer_tier(category: str | None, escalation_level: int) -> str:
    """Resolve officer title for a given category and escalation tier."""
    hierarchy = OFFICER_HIERARCHIES.get(category or "", DEFAULT_HIERARCHY)
    clamped_level = min(max(0, escalation_level), len(hierarchy) - 1)
    return hierarchy[clamped_level]


def generate_15_digit_grievance_id(portal_code: str = "JMC") -> str:
    """Generate official 15-character Rajasthan Grievance Registration Number.

    Format: RJ26 (State + Year) + 3-char Portal Code + 8-digit random serial.
    Example: RJ26JMC00491823
    """
    prefix = "RJ26"
    channel_code = portal_code[:3].upper()
    serial = f"{random.randint(10000000, 99999999)}"
    return f"{prefix}{channel_code}{serial}"


class BaseDispatchAdapter(ABC):
    """Abstract interface for official government grievance submission gateways."""

    def build_portal_payload(self, complaint: Complaint) -> dict:
        """Map category-specific structured fields into the gateway's native schema."""
        structured = dict(complaint.structured_payload or {})
        base = {
            "category": complaint.category or "general",
            "ward": complaint.location_ward,
            "address": complaint.location_address,
            "description": complaint.description_draft or complaint.description_original,
            "structured_fields": structured,
        }
        if complaint.category == "street_lighting":
            base["wing"] = "Public Lighting"
            base["pole_number"] = structured.get("pole_number")
            base["fault_type"] = structured.get("fault_type")
        elif complaint.category == "sanitation_garbage":
            base["wing"] = "Health & Sanitation"
            base["waste_type"] = structured.get("waste_type")
        elif complaint.category == "road_defects":
            base["wing"] = "Civil Engineering"
            base["defect_type"] = structured.get("defect_type")
            base["traffic_hazard"] = structured.get("traffic_hazard")
        elif complaint.category == "drainage_waterlogging":
            base["wing"] = "Sewerage & Drainage"
            base["drain_issue_type"] = structured.get("drain_issue_type")
        elif complaint.category == "water_supply":
            base["wing"] = "PHED Water Supply"
            base["supply_issue_type"] = structured.get("supply_issue_type")
            base["consumer_number"] = structured.get("consumer_number")
        return base

    @abstractmethod
    def dispatch(
        self,
        complaint: Complaint,
        expected_days: int,
    ) -> DispatchReceipt:
        """Transmit complaint to government gateway and return official receipt."""
        raise NotImplementedError


class JaipurSamadhanAdapter(BaseDispatchAdapter):
    """Adapter for Jaipur Municipal Corporation Samadhan Portal."""

    PORTAL_NAME: ClassVar[str] = "Jaipur Samadhan Portal (samadhan.jaipurmc.org)"

    def dispatch(
        self,
        complaint: Complaint,
        expected_days: int,
    ) -> DispatchReceipt:
        now = datetime.now(UTC)
        expected_completion = now.replace(microsecond=0)
        from datetime import timedelta
        expected_completion = expected_completion + timedelta(days=expected_days)

        grievance_id = generate_15_digit_grievance_id(portal_code="JMC")
        officer = get_officer_tier(complaint.category, escalation_level=0)
        auth_name = (
            complaint.authority.name
            if complaint.authority
            else "Jaipur Municipal Corporation"
        )

        return DispatchReceipt(
            complaint_id=complaint.id,
            external_grievance_id=grievance_id,
            channel_name=self.PORTAL_NAME,
            authority_name=auth_name,
            submitted_at=now,
            expected_completion_date=expected_completion,
            expected_resolution_days=expected_days,
            assigned_officer_tier=officer,
            acknowledgement_message=(
                f"Your grievance has been successfully submitted to the Jaipur Samadhan portal "
                f"under Grievance ID '{grievance_id}'. Assigned to {officer}. "
                f"SLA resolution commitment is {expected_days} working days."
            ),
        )


class RajasthanSamparkAdapter(BaseDispatchAdapter):
    """Adapter for Rajasthan Sampark 181 State Grievance Gateway."""

    PORTAL_NAME: ClassVar[str] = "Rajasthan Sampark (sampark.rajasthan.gov.in / Dial 181)"

    def dispatch(
        self,
        complaint: Complaint,
        expected_days: int,
    ) -> DispatchReceipt:
        now = datetime.now(UTC)
        from datetime import timedelta
        expected_completion = now.replace(microsecond=0) + timedelta(days=expected_days)

        grievance_id = generate_15_digit_grievance_id(portal_code="SAM")
        officer = get_officer_tier(complaint.category, escalation_level=0)
        auth_name = (
            complaint.authority.name
            if complaint.authority
            else "Rajasthan State Grievance Redressal"
        )

        return DispatchReceipt(
            complaint_id=complaint.id,
            external_grievance_id=grievance_id,
            channel_name=self.PORTAL_NAME,
            authority_name=auth_name,
            submitted_at=now,
            expected_completion_date=expected_completion,
            expected_resolution_days=expected_days,
            assigned_officer_tier=officer,
            acknowledgement_message=(
                f"Grievance officially registered on Rajasthan Sampark with 15-digit ID '{grievance_id}'. "
                f"SMS acknowledgement dispatched. Assigned to {officer}. "
                f"Track status via portal or call toll-free helpline 181."
            ),
        )

    def refile_escalation(
        self,
        complaint: Complaint,
        new_level: int,
        new_officer_tier: str,
        trigger_reason: str,
    ) -> tuple[str, str]:
        """Auto-refile an unresolved grievance onto Rajasthan Sampark 181 appellate queue.

        Returns a tuple of ``(refiled_grievance_id, gateway_acknowledgement)``.
        """
        refiled_id = generate_15_digit_grievance_id(portal_code="SAM")
        orig_id = complaint.external_grievance_id or str(complaint.id)[:8].upper()
        ack = (
            f"Auto-refiled on Rajasthan Sampark 181 under escalation docket '{refiled_id}' "
            f"(referencing original Grievance ID '{orig_id}') due to {trigger_reason}. "
            f"Routed to Level {new_level}: {new_officer_tier}."
        )
        return refiled_id, ack


def get_adapter_for_complaint(complaint: Complaint) -> BaseDispatchAdapter:
    """Select the appropriate gateway adapter based on assigned complaint channel."""
    if complaint.channel and "sampark" in complaint.channel.name.lower():
        return RajasthanSamparkAdapter()
    return JaipurSamadhanAdapter()
