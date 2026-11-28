"""Service layer for deterministic authority routing."""

import re
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User, UserRole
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

AREA_TO_ZONE_CODE: dict[str, str] = {
    "mansarovar": "IN-RJ-JAI-ZONE-MANSAROVAR",
    "malviya nagar": "IN-RJ-JAI-ZONE-MANSAROVAR",
    "gandhi nagar": "IN-RJ-JAI-ZONE-MANSAROVAR",
    "gopalpura": "IN-RJ-JAI-ZONE-MANSAROVAR",
    "durgapura": "IN-RJ-JAI-ZONE-MANSAROVAR",
    "civil lines": "IN-RJ-JAI-ZONE-CIVILLINES",
    "bapu nagar": "IN-RJ-JAI-ZONE-CIVILLINES",
    "c-scheme": "IN-RJ-JAI-ZONE-CIVILLINES",
    "panch batti": "IN-RJ-JAI-ZONE-CIVILLINES",
    "sodala": "IN-RJ-JAI-ZONE-CIVILLINES",
    "sanganer": "IN-RJ-JAI-ZONE-SANGANER",
    "jagatpura": "IN-RJ-JAI-ZONE-SANGANER",
    "pratap nagar": "IN-RJ-JAI-ZONE-SANGANER",
    "hawa mahal": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "amer": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "ajmeri gate": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "kishanpole": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "johri bazaar": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "raja park": "IN-RJ-JAI-ZONE-HAWAMAHAL",
    "vidhyadhar": "IN-RJ-JAI-ZONE-VIDHYADHAR",
    "vaishali nagar": "IN-RJ-JAI-ZONE-VIDHYADHAR",
    "jhotwara": "IN-RJ-JAI-ZONE-VIDHYADHAR",
    "murlipura": "IN-RJ-JAI-ZONE-VIDHYADHAR",
    "shastri nagar": "IN-RJ-JAI-ZONE-VIDHYADHAR",
}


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


def get_jurisdiction_subtree_ids(
    db: Session,
    root_jurisdiction_id: UUID,
) -> set[UUID]:
    """Return root jurisdiction ID plus all descendant jurisdiction IDs."""
    all_nodes = db.scalars(select(Jurisdiction)).all()
    children_map: dict[UUID | None, list[UUID]] = {}
    for node in all_nodes:
        children_map.setdefault(node.parent_id, []).append(node.id)

    visited: set[UUID] = set()
    stack = [root_jurisdiction_id]
    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        stack.extend(children_map.get(current, []))
    return visited


def resolve_jurisdiction_for_complaint(
    db: Session,
    ward: str | None = None,
    address: str | None = None,
    zone: str | None = None,
) -> Jurisdiction | None:
    """Resolve the most specific Jurisdiction node for a complaint location."""
    if ward:
        ward_clean = ward.strip()
        digits = re.findall(r"\d+", ward_clean)
        if digits:
            ward_num = digits[0]
            exact_ward = db.scalar(
                select(Jurisdiction).where(
                    Jurisdiction.level == JurisdictionLevel.WARD,
                    or_(
                        func.lower(Jurisdiction.name) == f"ward {ward_num}",
                        func.lower(Jurisdiction.code) == f"in-rj-jai-ward-{ward_num}",
                    ),
                )
            )
            if exact_ward:
                return exact_ward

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

    if zone:
        zone_clean = zone.strip()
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

    if address:
        address_lower = address.lower()
        zones = db.scalars(
            select(Jurisdiction).where(
                Jurisdiction.level == JurisdictionLevel.ZONE
            )
        ).all()
        for z in zones:
            zone_short = z.name.lower().replace(" zone", "")
            if z.name.lower() in address_lower or zone_short in address_lower:
                return z

        for area_kw, zone_code in AREA_TO_ZONE_CODE.items():
            if area_kw in address_lower:
                mapped_zone = db.scalar(
                    select(Jurisdiction).where(Jurisdiction.code == zone_code)
                )
                if mapped_zone:
                    return mapped_zone

    return db.scalar(
        select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI-JMC")
    )


def _find_best_jurisdiction(
    db: Session,
    request: RoutingRequest,
) -> Jurisdiction | None:
    """Find the most specific matching jurisdiction in the database."""
    return resolve_jurisdiction_for_complaint(
        db=db,
        ward=request.ward,
        address=request.address,
        zone=request.zone,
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


def find_accountable_official_for_complaint(
    db: Session,
    complaint: Complaint,
) -> User | None:
    """Find the most specific active government official responsible for a complaint."""
    jur_chain: list[UUID] = []
    if complaint.jurisdiction_id:
        current = db.get(Jurisdiction, complaint.jurisdiction_id)
        while current is not None:
            jur_chain.append(current.id)
            current = current.parent

    if complaint.authority_id:
        for jur_id in jur_chain:
            official = db.scalar(
                select(User).where(
                    User.role == UserRole.OFFICIAL,
                    User.is_active.is_(True),
                    User.authority_id == complaint.authority_id,
                    User.jurisdiction_id == jur_id,
                )
            )
            if official:
                return official

    for jur_id in jur_chain:
        nodal = db.scalar(
            select(User).where(
                User.role == UserRole.OFFICIAL,
                User.is_active.is_(True),
                User.authority_id.is_(None),
                User.jurisdiction_id == jur_id,
            )
        )
        if nodal:
            return nodal

    if complaint.authority_id:
        return db.scalar(
            select(User).where(
                User.role == UserRole.OFFICIAL,
                User.is_active.is_(True),
                User.authority_id == complaint.authority_id,
            )
        )

    return None


def attach_routing_and_official(
    db: Session,
    complaint: Complaint,
) -> RoutingResponse | None:
    """Resolve jurisdiction, authority, channel, and accountable official onto complaint."""
    matched_jur = resolve_jurisdiction_for_complaint(
        db=db,
        ward=complaint.location_ward,
        address=complaint.location_address,
    )
    if matched_jur is not None:
        complaint.jurisdiction_id = matched_jur.id

    result: RoutingResponse | None = None
    if complaint.category:
        routing_req = RoutingRequest(
            category=complaint.category,
            state="Rajasthan",
            district="Jaipur",
            ward=complaint.location_ward,
            address=complaint.location_address,
        )
        result = resolve_authority(db, routing_req)
        if result.status == RoutingStatus.RESOLVED and result.authority:
            complaint.authority_id = result.authority.id
            if result.channel:
                complaint.channel_id = result.channel.id

    if complaint.assigned_official_id is None:
        official = find_accountable_official_for_complaint(db, complaint)
        if official is not None:
            complaint.assigned_official_id = official.id

    return result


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

    result = attach_routing_and_official(db, complaint)

    if not result or result.status != RoutingStatus.RESOLVED or not result.authority:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(result.reason if result else None)
            or "Could not resolve authority for this complaint",
        )

    db.commit()
    db.refresh(complaint)

    return complaint
