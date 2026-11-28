"""Seed data and verified registry loader for Jaipur, Rajasthan."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.jurisdiction.models import (
    Authority,
    AuthorityResponsibility,
    ChannelType,
    ComplaintChannel,
    Jurisdiction,
    JurisdictionLevel,
)
from app.modules.jurisdiction.schemas import CategoryInfo

PILOT_CATEGORIES: dict[str, CategoryInfo] = {
    "street_lighting": CategoryInfo(
        key="street_lighting",
        name_en="Street Lighting",
        name_hi="स्ट्रीट लाइट",
        description="Broken, non-functional, flickering streetlights or dark poles.",
        expected_days=3,
        required_fields=["description", "location_address", "location_ward"],
    ),
    "sanitation_garbage": CategoryInfo(
        key="sanitation_garbage",
        name_en="Garbage & Sanitation",
        name_hi="कचरा व सफाई",
        description="Garbage pile-up, delayed collection, uncleaned public spaces.",
        expected_days=1,
        required_fields=["description", "location_address", "location_ward"],
    ),
    "road_defects": CategoryInfo(
        key="road_defects",
        name_en="Roads & Potholes",
        name_hi="सड़क मरम्मत व गड्ढे",
        description="Damaged local roads, open road-cuts, deep potholes.",
        expected_days=7,
        required_fields=["description", "location_address", "location_ward"],
    ),
    "drainage_waterlogging": CategoryInfo(
        key="drainage_waterlogging",
        name_en="Drainage & Waterlogging",
        name_hi="नाली व जलभराव",
        description="Clogged drains, overflow, standing water on streets.",
        expected_days=2,
        required_fields=["description", "location_address", "location_ward"],
    ),
    "water_supply": CategoryInfo(
        key="water_supply",
        name_en="Water Supply & Pipeline",
        name_hi="पेयजल व पाइपलाइन",
        description="No drinking water supply, contaminated water, or burst main pipeline.",
        expected_days=2,
        required_fields=[
            "description",
            "location_address",
            "location_ward",
            "supply_issue_type",
        ],
    ),
}


def seed_jaipur_registry(db: Session) -> None:
    """Idempotently seed the verified Jaipur authority registry."""
    # 1. State: Rajasthan
    state = db.scalar(select(Jurisdiction).where(Jurisdiction.code == "IN-RJ"))
    if not state:
        state = Jurisdiction(
            code="IN-RJ",
            name="Rajasthan",
            name_hi="राजस्थान",
            level=JurisdictionLevel.STATE,
            state_code="RJ",
        )
        db.add(state)
        db.flush()

    # 2. District: Jaipur
    district = db.scalar(select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI"))
    if not district:
        district = Jurisdiction(
            code="IN-RJ-JAI",
            name="Jaipur",
            name_hi="जयपुर",
            level=JurisdictionLevel.DISTRICT,
            parent_id=state.id,
            state_code="RJ",
            district_code="JAI",
        )
        db.add(district)
        db.flush()

    # 3. Local Body: Jaipur Municipal Corporation
    jmc = db.scalar(select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI-JMC"))
    if not jmc:
        jmc = Jurisdiction(
            code="IN-RJ-JAI-JMC",
            name="Jaipur Municipal Corporation",
            name_hi="जयपुर नगर निगम",
            level=JurisdictionLevel.LOCAL_BODY,
            parent_id=district.id,
            state_code="RJ",
            district_code="JAI",
        )
        db.add(jmc)
        db.flush()

    # 4. Zones & Wards
    zones_data = [
        ("IN-RJ-JAI-ZONE-MANSAROVAR", "Mansarovar Zone", "मानसरोवर ज़ोन", [
            ("IN-RJ-JAI-WARD-24", "Ward 24", "वार्ड 24"),
            ("IN-RJ-JAI-WARD-25", "Ward 25", "वार्ड 25"),
            ("IN-RJ-JAI-WARD-52", "Ward 52", "वार्ड 52"),
            ("IN-RJ-JAI-WARD-74", "Ward 74", "वार्ड 74"),
        ]),
        ("IN-RJ-JAI-ZONE-CIVILLINES", "Civil Lines Zone", "सिविल लाइन्स ज़ोन", [
            ("IN-RJ-JAI-WARD-42", "Ward 42", "वार्ड 42"),
            ("IN-RJ-JAI-WARD-43", "Ward 43", "वार्ड 43"),
            ("IN-RJ-JAI-WARD-72", "Ward 72", "वार्ड 72"),
        ]),
        ("IN-RJ-JAI-ZONE-SANGANER", "Sanganer Zone", "सांगानेर ज़ोन", [
            ("IN-RJ-JAI-WARD-75", "Ward 75", "वार्ड 75"),
            ("IN-RJ-JAI-WARD-76", "Ward 76", "वार्ड 76"),
        ]),
        ("IN-RJ-JAI-ZONE-HAWAMAHAL", "Hawa Mahal Zone", "हवा महल ज़ोन", [
            ("IN-RJ-JAI-WARD-68", "Ward 68", "वार्ड 68"),
            ("IN-RJ-JAI-WARD-91", "Ward 91", "वार्ड 91"),
        ]),
        ("IN-RJ-JAI-ZONE-VIDHYADHAR", "Vidhyadhar Nagar Zone", "विद्याधर नगर ज़ोन", [
            ("IN-RJ-JAI-WARD-110", "Ward 110", "वार्ड 110"),
        ]),
    ]

    for zone_code, zone_name, zone_hi, wards in zones_data:
        zone = db.scalar(select(Jurisdiction).where(Jurisdiction.code == zone_code))
        if not zone:
            zone = Jurisdiction(
                code=zone_code,
                name=zone_name,
                name_hi=zone_hi,
                level=JurisdictionLevel.ZONE,
                parent_id=jmc.id,
                state_code="RJ",
                district_code="JAI",
            )
            db.add(zone)
            db.flush()

        for ward_code, ward_name, ward_hi in wards:
            ward = db.scalar(select(Jurisdiction).where(Jurisdiction.code == ward_code))
            if not ward:
                ward = Jurisdiction(
                    code=ward_code,
                    name=ward_name,
                    name_hi=ward_hi,
                    level=JurisdictionLevel.WARD,
                    parent_id=zone.id,
                    state_code="RJ",
                    district_code="JAI",
                )
                db.add(ward)
                db.flush()

    # 5. Authorities
    authorities_data = [
        (
            "JMC_LIGHTING",
            "Jaipur Municipal Corporation - Public Lighting Wing",
            "जयपुर नगर निगम - प्रकाश शाखा",
            "Electrical & Public Lighting",
            "0141-2742823",
            "https://samadhan.jaipurmc.org",
        ),
        (
            "JMC_SANITATION",
            "Jaipur Municipal Corporation - Health & Sanitation Wing",
            "जयपुर नगर निगम - स्वास्थ्य व सफाई शाखा",
            "Health & Solid Waste Management",
            "0141-2741424",
            "https://samadhan.jaipurmc.org",
        ),
        (
            "JMC_CIVIL",
            "Jaipur Municipal Corporation - Civil Engineering Wing",
            "जयपुर नगर निगम - निर्माण एवं सड़क शाखा",
            "Public Works & Engineering",
            "0141-2742823",
            "https://samadhan.jaipurmc.org",
        ),
        (
            "JMC_DRAINAGE",
            "Jaipur Municipal Corporation - Sewerage & Drainage Wing",
            "जयपुर नगर निगम - सीवरेज व नाली शाखा",
            "Sewerage & Storm Water Drainage",
            "0141-2742823",
            "https://samadhan.jaipurmc.org",
        ),
        (
            "PHED_JAIPUR",
            "Public Health Engineering Department (PHED / Jaipur Jal Board)",
            "जन स्वास्थ्य अभियांत्रिकी विभाग (जलदाय विभाग जयपुर)",
            "Drinking Water Supply & Pipelines",
            "0141-2222585",
            "https://sampark.rajasthan.gov.in",
        ),
    ]

    authorities_map: dict[str, Authority] = {}
    for code, name, name_hi, dept, phone, url in authorities_data:
        auth = db.scalar(select(Authority).where(Authority.code == code))
        if not auth:
            auth = Authority(
                code=code,
                name=name,
                name_hi=name_hi,
                department=dept,
                helpline_phone=phone,
                official_portal_url=url,
                citizen_charter_url="https://samadhan.jaipurmc.org/CitizenCharter",
                is_active=True,
            )
            db.add(auth)
            db.flush()
        authorities_map[code] = auth

    # 6. Channels
    samadhan_portal = db.scalar(
        select(ComplaintChannel).where(
            ComplaintChannel.name == "Jaipur Samadhan Citizen Portal"
        )
    )
    if not samadhan_portal:
        samadhan_portal = ComplaintChannel(
            authority_id=authorities_map["JMC_LIGHTING"].id,
            name="Jaipur Samadhan Citizen Portal",
            channel_type=ChannelType.CITIZEN_GUIDED,
            url="https://samadhan.jaipurmc.org/ComplaintRegistrationByWebsite/AddComplaintRegistrationByWebsite",
            requires_otp=True,
            requires_captcha=True,
            is_active=True,
        )
        db.add(samadhan_portal)
        db.flush()

    # 7. Responsibility Matrix (Category -> JMC)
    responsibilities_data = [
        (
            "street_lighting",
            authorities_map["JMC_LIGHTING"].id,
            samadhan_portal.id,
            3,
            "https://samadhan.jaipurmc.org/CitizenCharter/StreetLight",
        ),
        (
            "sanitation_garbage",
            authorities_map["JMC_SANITATION"].id,
            samadhan_portal.id,
            1,
            "https://samadhan.jaipurmc.org/CitizenCharter/Cleanliness",
        ),
        (
            "road_defects",
            authorities_map["JMC_CIVIL"].id,
            samadhan_portal.id,
            7,
            "https://samadhan.jaipurmc.org/CitizenCharter/Roads",
        ),
        (
            "drainage_waterlogging",
            authorities_map["JMC_DRAINAGE"].id,
            samadhan_portal.id,
            2,
            "https://samadhan.jaipurmc.org/CitizenCharter/Drainage",
        ),
        (
            "water_supply",
            authorities_map["PHED_JAIPUR"].id,
            samadhan_portal.id,
            2,
            "https://phedwater.rajasthan.gov.in",
        ),
    ]

    for category, auth_id, channel_id, sla_days, source_url in responsibilities_data:
        resp = db.scalar(
            select(AuthorityResponsibility).where(
                AuthorityResponsibility.category == category,
                AuthorityResponsibility.jurisdiction_id == jmc.id,
            )
        )
        if not resp:
            resp = AuthorityResponsibility(
                category=category,
                jurisdiction_id=jmc.id,
                authority_id=auth_id,
                channel_id=channel_id,
                expected_resolution_days=sla_days,
                source_reference=source_url,
                is_active=True,
            )
            db.add(resp)

    db.commit()
