"""Service layer for deterministic authority routing."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.complaints.models import Complaint
from app.modules.jurisdiction.models import (
    Authority,
    AuthorityResponsibility,
    Jurisdiction,
    JurisdictionLevel,
)
from app.modules.jurisdiction.schemas import (
    AuthorityInfo,
    CategoryInfo,
    ChannelInfo,
    RoutingRequest,
    RoutingResponse,
    RoutingStatus,
)
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES


def get_supported_categories() -> list[CategoryInfo]:
    """Return all verified pilot complaint categories."""
    return list(PILOT_CATEGORIES.values())


def get_authorities(db: Session) -> list[Authority]:
    """Return all registered government authorities."""
    statement = (
        select(Authority)
        .where(Authority.is_active.is_(True))
        .order_by(Authority.name.asc())
    )
    return list(db.scalars(statement).all())


def get_jurisdictions(
    db: Session,
    level: JurisdictionLevel | None = None,
) -> list[Jurisdiction]:
    """Return geographic jurisdictions, optionally filtered by level."""
    statement = select(Jurisdiction).order_by(Jurisdiction.name.asc())
    if level is not None:
        statement = statement.where(Jurisdiction.level == level)
    return list(db.scalars(statement).all())


def _find_best_jurisdiction(
    db: Session,
    request: RoutingRequest,
) -> Jurisdiction | None:
    """Find the most specific matching jurisdiction in the database."""
    # 1. Search for specific ward if provided
    if request.ward:
        ward_clean = request.ward.strip()
        ward_match = db.scalar(
            select(Jurisdiction).where(
                Jurisdiction.level == JurisdictionLevel.WARD,
                or_(
                    Jurisdiction.name.ilike(f"%{ward_clean}%"),
                    Jurisdiction.code.ilike(f"%{ward_clean}%"),
                ),
            )
        )
        if ward_match:
            return ward_match

    # 2. Search for specific zone if provided
    if request.zone:
        zone_clean = request.zone.strip()
        zone_match = db.scalar(
            select(Jurisdiction).where(
                Jurisdiction.level == JurisdictionLevel.ZONE,
                or_(
                    Jurisdiction.name.ilike(f"%{zone_clean}%"),
                    Jurisdiction.code.ilike(f"%{zone_clean}%"),
                ),
            )
        )
        if zone_match:
            return zone_match

    # 3. Check if address mentions any known zone/ward name
    if request.address:
        address_lower = request.address.lower()
        zones = db.scalars(
            select(Jurisdiction).where(
                Jurisdiction.level == JurisdictionLevel.ZONE
            )
        ).all()
        for z in zones:
            if z.name.lower() in address_lower:
                return z

    # 4. Fallback to Jaipur Municipal Corporation local body level
    return db.scalar(
        select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI-JMC")
    )


def resolve_authority(
    db: Session,
    request: RoutingRequest,
) -> RoutingResponse:
    """Deterministically resolve the responsible authority and submission channel."""
    # 1. Category validation
    category_info = PILOT_CATEGORIES.get(request.category)
    if not category_info:
        return RoutingResponse(
            status=RoutingStatus.UNSUPPORTED,
            category=request.category,
            reason=(
                f"Category '{request.category}' is not supported in the pilot registry. "
                f"Supported categories: {list(PILOT_CATEGORIES.keys())}"
            ),
        )

    # 2. Geographic boundary validation (Pilot is strictly Jaipur, Rajasthan)
    state_norm = request.state.lower().strip()
    district_norm = request.district.lower().strip()

    if state_norm not in ("rajasthan", "rj") or district_norm not in (
        "jaipur",
        "jai",
    ):
        return RoutingResponse(
            status=RoutingStatus.UNSUPPORTED,
            category=request.category,
            reason=(
                "Authority routing for this jurisdiction has not yet been verified. "
                "Pilot coverage is currently limited to Jaipur, Rajasthan."
            ),
        )

    # 3. Find most specific jurisdiction
    matched_jurisdiction = _find_best_jurisdiction(db, request)
    if not matched_jurisdiction:
        return RoutingResponse(
            status=RoutingStatus.UNSUPPORTED,
            category=request.category,
            reason="Could not resolve jurisdiction within Jaipur Municipal Corporation.",
        )

    # 4. Query responsibility matrix (walk up parent hierarchy if needed)
    current_jur: Jurisdiction | None = matched_jurisdiction
    responsibility: AuthorityResponsibility | None = None

    while current_jur is not None:
        responsibility = db.scalar(
            select(AuthorityResponsibility).where(
                AuthorityResponsibility.category == request.category,
                AuthorityResponsibility.jurisdiction_id == current_jur.id,
                AuthorityResponsibility.is_active.is_(True),
            )
        )
        if responsibility is not None:
            break
        current_jur = current_jur.parent

    if not responsibility or not responsibility.authority:
        return RoutingResponse(
            status=RoutingStatus.UNSUPPORTED,
            category=request.category,
            jurisdiction_name=matched_jurisdiction.name,
            reason="No verified authority responsibility rule found for this category and jurisdiction.",
        )

    return RoutingResponse(
        status=RoutingStatus.RESOLVED,
        category=request.category,
        authority=AuthorityInfo.model_validate(responsibility.authority),
        channel=(
            ChannelInfo.model_validate(responsibility.channel)
            if responsibility.channel
            else None
        ),
        expected_resolution_days=responsibility.expected_resolution_days,
        required_fields=category_info.required_fields,
        source_reference=responsibility.source_reference,
        jurisdiction_name=matched_jurisdiction.name,
    )


def resolve_and_attach_to_complaint(
    db: Session,
    user: User,
    complaint_id: UUID,
) -> Complaint:
    """Resolve authority for a citizen's complaint draft and persist the association."""
    complaint = db.get(Complaint, complaint_id)

    if complaint is None or complaint.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found",
        )

    if not complaint.category:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Complaint must have a category set before authority can be resolved",
        )

    routing_req = RoutingRequest(
        category=complaint.category,
        state="Rajasthan",
        district="Jaipur",
        ward=complaint.location_ward,
        address=complaint.location_address,
    )

    result = resolve_authority(db, routing_req)

    if result.status != RoutingStatus.RESOLVED or not result.authority:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.reason or "Could not resolve authority for this complaint",
        )

    complaint.authority_id = result.authority.id
    if result.channel:
        complaint.channel_id = result.channel.id

    db.commit()
    db.refresh(complaint)

    return complaint
