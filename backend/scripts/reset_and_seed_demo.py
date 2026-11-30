"""Clear the local development database and populate clean, realistic demo data.

Usage (from backend/):
    .venv/bin/python -m scripts.reset_and_seed_demo
"""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

# Register all SQLAlchemy models before queries
import app.modules.auth.models
import app.modules.cases.models
import app.modules.complaints.models
import app.modules.jurisdiction.models
import app.modules.knowledge.models  # noqa: F401
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.knowledge_ingestion.index import ingest_all_approved_sources
from app.modules.admin.seed_data import seed_official_accounts
from app.modules.auth.models import User, UserRole
from app.modules.cases.models import Case, CaseStatus, Message
from app.modules.complaints.models import (
    CitizenNotification,
    Complaint,
    ComplaintEvent,
    ComplaintStatus,
    ComplaintUpvote,
    NoticeStatus,
    NoticeType,
    OfficialAccountabilityNotice,
)
from app.modules.jurisdiction.models import Authority, ComplaintChannel, Jurisdiction
from app.modules.jurisdiction.seed_data import seed_jaipur_registry


def _sha256_hex(text_value: str) -> str:
    return hashlib.sha256(text_value.encode("utf-8")).hexdigest()


def clear_database(db: Session) -> None:
    """Truncate all application tables while keeping Alembic schema intact."""
    db_name = make_url(settings.database_url).database
    if db_name == "civicos_test":
        raise RuntimeError("Refusing to run demo reset script against civicos_test.")

    tables = [
        "complaint_upvotes",
        "citizen_notifications",
        "complaint_events",
        "official_accountability_notices",
        "complaints",
        "messages",
        "cases",
        "document_chunks",
        "government_documents",
        "users",
        "complaint_channels",
        "authority_responsibilities",
        "authorities",
        "jurisdictions",
    ]
    db.execute(text(f"TRUNCATE TABLE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    db.commit()


def _add_case_with_messages(
    db: Session,
    *,
    user: User,
    title: str,
    service_type: str,
    description: str,
    status: CaseStatus,
    created_at: datetime,
    convo: list[tuple[str, datetime]],
) -> Case:
    case = Case(
        id=uuid.uuid4(),
        user_id=user.id,
        title=title,
        service_type=service_type,
        description=description,
        status=status,
        created_at=created_at,
        updated_at=convo[-1][1] if convo else created_at,
    )
    db.add(case)
    db.flush()

    for content, msg_ts in convo:
        db.add(
            Message(
                case_id=case.id,
                content=content,
                created_at=msg_ts,
            )
        )
    db.flush()
    return case


def seed_demo_data(db: Session) -> dict[str, int]:
    """Seed baseline registry, knowledge base, officials, and realistic citizen grievances."""
    now = datetime.now(UTC)

    # 1. Baseline Jaipur registry, Citizen Charter RAG corpus, and official accounts
    seed_jaipur_registry(db)
    ingest_all_approved_sources(db)
    seed_official_accounts(db)

    authorities = {a.code: a for a in db.scalars(select(Authority)).all()}
    jurisdictions = {j.code: j for j in db.scalars(select(Jurisdiction)).all()}
    officials = {
        u.email: u for u in db.scalars(select(User)).all()
    }
    channel = db.scalar(select(ComplaintChannel))

    commissioner = officials["commissioner@jaipurmc.gov.in"]
    je_lighting = officials["je.lighting.mansarovar@jaipurmc.gov.in"]
    csi_sanitation = officials["csi.sanitation.civillines@jaipurmc.gov.in"]
    je_civil = officials["je.civil.sanganer@jaipurmc.gov.in"]
    je_drainage = officials["je.drainage.hawamahal@jaipurmc.gov.in"]
    nodal_vidhyadhar = officials["nodal.vidhyadhar@jaipurmc.gov.in"]

    # 2. Seed primary demo citizen + additional Jaipur citizens for realistic multi-user clusters
    demo_citizen = User(
        full_name="Aarav Sharma",
        email="citizen@jansaarthi.in",
        hashed_password=hash_password("Citizen@Jaipur123"),
        role=UserRole.CITIZEN,
        is_active=True,
    )
    priya = User(
        full_name="Priya Mehta",
        email="priya.mehta@jaipurcitizen.in",
        hashed_password=hash_password("Citizen@Jaipur123"),
        role=UserRole.CITIZEN,
        is_active=True,
    )
    rohit = User(
        full_name="Rohit Verma",
        email="rohit.verma@jaipurcitizen.in",
        hashed_password=hash_password("Citizen@Jaipur123"),
        role=UserRole.CITIZEN,
        is_active=True,
    )
    sunita = User(
        full_name="Sunita Pareek",
        email="sunita.pareek@jaipurcitizen.in",
        hashed_password=hash_password("Citizen@Jaipur123"),
        role=UserRole.CITIZEN,
        is_active=True,
    )
    db.add_all([demo_citizen, priya, rohit, sunita])
    db.flush()

    # ------------------------------------------------------------------
    # Citizen Case 1 (demo_citizen): Auto-Escalated & 181 Auto-Refiled + Unread Bell Alert
    # ------------------------------------------------------------------
    t1_sub = now - timedelta(days=5, hours=3)
    t1_esc1 = now - timedelta(days=2, hours=2)
    t1_esc2 = now - timedelta(hours=14)
    draft_1 = (
        "To, Executive Engineer (Electrical), Jaipur Municipal Corporation (Greater).\n\n"
        "Subject: Non-functional main-road streetlight poles at Shipra Path, Ward 24.\n\n"
        "Under Section 4 of the Rajasthan Guaranteed Delivery of Public Services Act 2011, "
        "this grievance is filed for 3 consecutive dark streetlight poles (Pole #12–#14) near "
        "Shipra Path VT Road crossing, Mansarovar Sector 3 (Ward 24). Committed SLA: 3 Working Days."
    )
    c1_case = _add_case_with_messages(
        db,
        user=demo_citizen,
        title="Dark Main Road Streetlights - Mansarovar Ward 24",
        service_type="street_lighting",
        description="Three consecutive streetlight poles out near Shipra Path VT Road crossing.",
        status=CaseStatus.SUBMITTED,
        created_at=t1_sub,
        convo=[
            ("The streetlights near Shipra Path VT Road crossing in Mansarovar Ward 24 have been off for 5 days.", t1_sub - timedelta(minutes=6)),
            ("Your formal complaint draft is ready. Review and click Approve to submit to JMC Greater (3-day SLA).", t1_sub - timedelta(minutes=3)),
            ("Your grievance has been officially registered.\n• Registration ID: 'RJ26JMC00481920'\n• Status: Gateway Dispatched", t1_sub),
            (
                (
                    "⚡ [Automated SLA Watchdog Update]\n"
                    "Due to SLA breach and lack of official resolution, this grievance was escalated to Level 2 "
                    "(Additional Commissioner & First Appellate Authority) and auto-refiled on Rajasthan Sampark 181 "
                    "under Docket ID RJ26SAM1819042."
                ),
                t1_esc2,
            ),
        ],
    )
    c1 = Complaint(
        case_id=c1_case.id,
        user_id=demo_citizen.id,
        category="street_lighting",
        description_original="Streetlight poles #12-#14 non-functional near Shipra Path VT Road crossing.",
        description_draft=draft_1,
        language_code="en",
        location_address="Shipra Path, near VT Road Crossing, Mansarovar Sector 3",
        location_ward="Ward 24",
        structured_payload={"pole_number": "Pole #12-#14", "landmark": "VT Road Crossing"},
        jurisdiction_id=jurisdictions["IN-RJ-JAI-WARD-24"].id,
        authority_id=authorities["JMC_LIGHTING"].id,
        channel_id=channel.id if channel else None,
        assigned_official_id=je_lighting.id,
        status=ComplaintStatus.SUBMITTED,
        approved_at=t1_sub - timedelta(minutes=1),
        payload_checksum_sha256=_sha256_hex(draft_1),
        external_grievance_id="RJ26JMC00481920",
        submitted_at=t1_sub,
        assigned_at=t1_sub,
        expected_resolution_days=3,
        expected_completion_date=t1_sub + timedelta(days=3),
        escalation_level=2,
        escalated_at=t1_esc2,
        reminder_count=2,
        assigned_officer_tier="Additional Commissioner / Appellate Authority (Public Lighting)",
        auto_escalated=True,
        auto_refiled_count=1,
        refiled_grievance_id="RJ26SAM1819042",
        last_auto_escalation_at=t1_esc2,
        next_auto_escalation_at=None,
        has_evidence=True,
        evidence_verified=True,
        evidence_confidence=0.88,
        gps_latitude=26.8549,
        gps_longitude=75.7642,
    )
    db.add(c1)
    db.flush()

    db.add_all([
        ComplaintEvent(
            complaint_id=c1.id,
            actor_user_id=demo_citizen.id,
            actor_role="citizen",
            event_type="submitted",
            title="Officially Submitted to JMC Portal",
            description="Transmitted under Registration ID RJ26JMC00481920 with verified EXIF GPS photo.",
            from_status="approved",
            to_status="submitted",
            officer_tier="Junior Engineer (Electrical), Mansarovar",
            created_at=t1_sub,
        ),
        ComplaintEvent(
            complaint_id=c1.id,
            actor_user_id=None,
            actor_role="system_watchdog",
            event_type="auto_escalated",
            title="Auto-Escalated to Level 1 (24h Inaction)",
            description="No official acknowledgement within 24 hours; escalated to Executive Engineer (Electrical).",
            from_status="submitted",
            to_status="submitted",
            officer_tier="Executive Engineer (Electrical)",
            created_at=t1_esc1,
        ),
        ComplaintEvent(
            complaint_id=c1.id,
            actor_user_id=None,
            actor_role="system_watchdog",
            event_type="auto_escalated",
            title="Tier-2 SLA Breach & 181 Auto-Refiling",
            description="3-day statutory SLA expired without resolution. Auto-refiled under Sampark 181 Docket RJ26SAM1819042.",
            from_status="submitted",
            to_status="submitted",
            officer_tier="Additional Commissioner / Appellate Authority (Public Lighting)",
            created_at=t1_esc2,
        ),
    ])

    db.add(
        CitizenNotification(
            user_id=demo_citizen.id,
            complaint_id=c1.id,
            case_id=c1_case.id,
            notification_type="auto_escalated_181",
            title="Auto-Escalated & Refiled under 181",
            message="Your Ward 24 streetlight grievance was unanswered past SLA and auto-refiled to Additional Commissioner (Docket RJ26SAM1819042).",
            refiled_grievance_id="RJ26SAM1819042",
            escalation_level=2,
            is_read=False,
            created_at=t1_esc2,
        )
    )

    # ------------------------------------------------------------------
    # Citizen Case 2 (demo_citizen): Unacknowledged > 24h -> Live Sweep Trigger Candidate!
    # ------------------------------------------------------------------
    t2_sub = now - timedelta(hours=30)
    draft_2 = (
        "To, Assistant Engineer (PHED / Jaipur Jal Board), Civil Lines Zone.\n\n"
        "Subject: Contaminated, foul-smelling drinking water supply in Ward 42.\n\n"
        "Under Section 4 of the Rajasthan Guaranteed Delivery of Public Services Act 2011, "
        "morning tap water in Sector 5 near Ajmer Road Metro Pillar 34 (Ward 42) is turbid and foul-smelling "
        "for the last 3 days. Committed SLA: 2 Working Days."
    )
    c2_case = _add_case_with_messages(
        db,
        user=demo_citizen,
        title="Contaminated Tap Water Supply - Civil Lines Ward 42",
        service_type="water_supply",
        description="Dirty, foul-smelling tap water and very low morning pressure in Ward 42.",
        status=CaseStatus.SUBMITTED,
        created_at=t2_sub,
        convo=[
            ("In Civil Lines Ward 42 near Ajmer Road Metro Pillar 34, tap water is dirty and foul-smelling for 3 days.", t2_sub - timedelta(minutes=5)),
            ("Your formal PHED complaint draft is ready. Click Approve to transmit (2-day SLA).", t2_sub - timedelta(minutes=2)),
            ("Your grievance has been officially registered under PHED ID 'RJ26PHED0049104'.", t2_sub),
        ],
    )
    c2 = Complaint(
        case_id=c2_case.id,
        user_id=demo_citizen.id,
        category="water_supply",
        description_original="Contaminated, foul-smelling morning tap water near Ajmer Road Metro Pillar 34.",
        description_draft=draft_2,
        language_code="en",
        location_address="Near Ajmer Road Metro Pillar 34, Civil Lines",
        location_ward="Ward 42",
        structured_payload={
            "supply_issue_type": "Contaminated / Foul Smelling Water",
            "supply_timing": "6:00 AM - 7:30 AM",
        },
        jurisdiction_id=jurisdictions["IN-RJ-JAI-WARD-42"].id,
        authority_id=authorities["PHED_JAIPUR"].id,
        channel_id=channel.id if channel else None,
        assigned_official_id=csi_sanitation.id,
        status=ComplaintStatus.SUBMITTED,
        approved_at=t2_sub - timedelta(minutes=1),
        payload_checksum_sha256=_sha256_hex(draft_2),
        external_grievance_id="RJ26PHED0049104",
        submitted_at=t2_sub,
        assigned_at=t2_sub,
        expected_resolution_days=2,
        expected_completion_date=t2_sub + timedelta(days=2),
        escalation_level=0,
        reminder_count=0,
        assigned_officer_tier="Assistant Engineer (PHED / Jal Board), Civil Lines",
        auto_escalated=False,
        next_auto_escalation_at=t2_sub + timedelta(hours=24),
        has_evidence=False,
        evidence_verified=False,
    )
    db.add(c2)
    db.flush()
    db.add(
        ComplaintEvent(
            complaint_id=c2.id,
            actor_user_id=demo_citizen.id,
            actor_role="citizen",
            event_type="submitted",
            title="Officially Submitted to PHED Portal",
            description="Registered under RJ26PHED0049104. Waiting 30h with no official acknowledgement (ready for auto-escalation).",
            from_status="approved",
            to_status="submitted",
            officer_tier="Assistant Engineer (PHED / Jal Board), Civil Lines",
            created_at=t2_sub,
        )
    )

    # ------------------------------------------------------------------
    # Citizen Case 3 (demo_citizen): In Progress (Great for testing Citizen "Issue Sorted" + "Delete Chat")
    # ------------------------------------------------------------------
    t3_sub = now - timedelta(hours=18)
    t3_act = now - timedelta(hours=4)
    draft_3 = (
        "To, Chief Sanitation Inspector (CSI), Health & Sanitation Wing, JMC Heritage.\n\n"
        "Subject: Overflowing community garbage hopper in Ward 43.\n\n"
        "Solid waste hopper near Sodala Sabzi Mandi Road, Ward 43 has overflowed onto the street, "
        "causing severe sanitation hazard. Committed SLA: 1 Working Day."
    )
    c3_case = _add_case_with_messages(
        db,
        user=demo_citizen,
        title="Overflowing Garbage Hopper - Ward 43",
        service_type="sanitation_garbage",
        description="Overflowing community garbage hopper blocking lane near Sodala Sabzi Mandi.",
        status=CaseStatus.IN_PROGRESS,
        created_at=t3_sub,
        convo=[
            ("The community dustbin near Sodala Sabzi Mandi in Ward 43 is overflowing onto the road.", t3_sub - timedelta(minutes=4)),
            ("Your sanitation grievance draft is prepared for JMC Health & Sanitation Wing (1-day SLA).", t3_sub - timedelta(minutes=2)),
            ("Your grievance has been officially registered under ID 'RJ26JMC0050122'.", t3_sub),
        ],
    )
    c3 = Complaint(
        case_id=c3_case.id,
        user_id=demo_citizen.id,
        category="sanitation_garbage",
        description_original="Overflowing community garbage hopper near Sodala Sabzi Mandi Road.",
        description_draft=draft_3,
        language_code="en",
        location_address="Near Sodala Sabzi Mandi Road",
        location_ward="Ward 43",
        structured_payload={"waste_type": "Overflowing Public Dustbin / Hopper"},
        jurisdiction_id=jurisdictions["IN-RJ-JAI-WARD-43"].id,
        authority_id=authorities["JMC_SANITATION"].id,
        channel_id=channel.id if channel else None,
        assigned_official_id=csi_sanitation.id,
        status=ComplaintStatus.IN_PROGRESS,
        approved_at=t3_sub - timedelta(minutes=1),
        payload_checksum_sha256=_sha256_hex(draft_3),
        external_grievance_id="RJ26JMC0050122",
        submitted_at=t3_sub,
        assigned_at=t3_sub,
        acknowledged_at=now - timedelta(hours=10),
        last_official_action_at=t3_act,
        expected_resolution_days=1,
        expected_completion_date=t3_sub + timedelta(days=1),
        escalation_level=0,
        assigned_officer_tier="Chief Sanitation Inspector (CSI), Civil Lines",
        has_evidence=True,
        evidence_verified=True,
        evidence_confidence=0.91,
        gps_latitude=26.8981,
        gps_longitude=75.7793,
    )
    db.add(c3)
    db.flush()
    db.add_all([
        ComplaintEvent(
            complaint_id=c3.id,
            actor_user_id=demo_citizen.id,
            actor_role="citizen",
            event_type="submitted",
            title="Submitted to Sanitation Wing",
            description="Registered under RJ26JMC0050122 with photo proof.",
            from_status="approved",
            to_status="submitted",
            officer_tier="Chief Sanitation Inspector (CSI), Civil Lines",
            created_at=t3_sub,
        ),
        ComplaintEvent(
            complaint_id=c3.id,
            actor_user_id=csi_sanitation.id,
            actor_role="official",
            event_type="status_changed",
            title="Sanitation Crew Dispatched",
            description="JCB hopper clearing van dispatched to Sodala Sabzi Mandi Road for evening shift.",
            from_status="submitted",
            to_status="in_progress",
            officer_tier="Chief Sanitation Inspector (CSI), Civil Lines",
            created_at=t3_act,
        ),
    ])

    # ------------------------------------------------------------------
    # Citizen Case 4 (demo_citizen): Awaiting Citizen Approval (Live Approve & Submit Demo!)
    # ------------------------------------------------------------------
    t4_draft = now - timedelta(hours=2)
    draft_4 = (
        "To, Junior Engineer (Civil), Public Works Wing, Jaipur Municipal Corporation.\n\n"
        "Subject: Deep carriageway pothole near Sanganer Stadium, Ward 75.\n\n"
        "Under Section 4 of the Rajasthan Guaranteed Delivery of Public Services Act 2011, "
        "a deep pothole on Main Tonk Road service lane opposite Sanganer Stadium (Ward 75) "
        "is causing two-wheeler skids and traffic congestion. Committed SLA: 7 Working Days."
    )
    c4_case = _add_case_with_messages(
        db,
        user=demo_citizen,
        title="Road Pothole Opposite Sanganer Stadium - Ward 75",
        service_type="road_defects",
        description="Deep road pothole opposite Sanganer Stadium main gate.",
        status=CaseStatus.DRAFT,
        created_at=t4_draft,
        convo=[
            ("There is a deep dangerous pothole opposite Sanganer Stadium main gate in Ward 75.", t4_draft - timedelta(minutes=2)),
            (
                (
                    "Your formal complaint draft is ready for review:\n\n"
                    "• Authority: Jaipur Municipal Corporation - Civil Engineering Wing\n"
                    "• SLA: 7 Working Days\n\n"
                    "Please review the details below and click Approve & Submit Petition."
                ),
                t4_draft,
            ),
        ],
    )
    db.add(
        Complaint(
            case_id=c4_case.id,
            user_id=demo_citizen.id,
            category="road_defects",
            description_original="Deep dangerous pothole opposite Sanganer Stadium main gate, Ward 75.",
            description_draft=draft_4,
            language_code="en",
            location_address="Opposite Sanganer Stadium Main Gate, Tonk Road Service Lane",
            location_ward="Ward 75",
            structured_payload={"defect_type": "Deep Carriageway Pothole"},
            jurisdiction_id=jurisdictions["IN-RJ-JAI-WARD-75"].id,
            authority_id=authorities["JMC_CIVIL"].id,
            channel_id=channel.id if channel else None,
            assigned_official_id=je_civil.id,
            status=ComplaintStatus.DRAFT,
            payload_checksum_sha256=_sha256_hex(draft_4),
            expected_resolution_days=7,
            assigned_officer_tier="Junior Engineer (Civil), Sanganer Zone",
        )
    )

    # ------------------------------------------------------------------
    # Citizen Case 5 (demo_citizen): Resolved Case (Shows Closed/Resolved + Delete Chat)
    # ------------------------------------------------------------------
    t5_sub = now - timedelta(days=4)
    t5_res = now - timedelta(days=2, hours=5)
    draft_5 = (
        "To, Junior Engineer (Drainage), Hawa Mahal Zone.\n\n"
        "Subject: Blocked storm drain causing waterlogging near Johari Bazaar, Ward 68.\n\n"
        "Desilting required for choked roadside culvert near Johari Bazaar Gate, Ward 68."
    )
    c5_case = _add_case_with_messages(
        db,
        user=demo_citizen,
        title="Choked Storm Drain Johari Bazaar - Ward 68",
        service_type="drainage_waterlogging",
        description="Blocked storm drain cleared and confirmed resolved.",
        status=CaseStatus.COMPLETED,
        created_at=t5_sub,
        convo=[
            ("Water is stagnating near Johari Bazaar gate in Ward 68 due to a choked drain.", t5_sub - timedelta(minutes=3)),
            ("Your grievance was officially submitted under ID 'RJ26JMC0047881'.", t5_sub),
            ("Thank you for confirming. This grievance is now marked as Resolved.", t5_res),
        ],
    )
    c5 = Complaint(
        case_id=c5_case.id,
        user_id=demo_citizen.id,
        category="drainage_waterlogging",
        description_original="Blocked storm drain causing waterlogging near Johari Bazaar Gate.",
        description_draft=draft_5,
        language_code="en",
        location_address="Near Johari Bazaar Gate",
        location_ward="Ward 68",
        jurisdiction_id=jurisdictions["IN-RJ-JAI-WARD-68"].id,
        authority_id=authorities["JMC_DRAINAGE"].id,
        channel_id=channel.id if channel else None,
        assigned_official_id=je_drainage.id,
        status=ComplaintStatus.RESOLVED,
        approved_at=t5_sub - timedelta(minutes=1),
        payload_checksum_sha256=_sha256_hex(draft_5),
        external_grievance_id="RJ26JMC0047881",
        submitted_at=t5_sub,
        assigned_at=t5_sub,
        acknowledged_at=t5_sub + timedelta(hours=3),
        last_official_action_at=t5_res,
        resolved_at=t5_res,
        resolution_notes="Drainage desilting team cleared blockage; water flow restored and citizen confirmed.",
        expected_resolution_days=2,
        expected_completion_date=t5_sub + timedelta(days=2),
        assigned_officer_tier="Junior Engineer (Drainage), Hawa Mahal Zone",
    )
    db.add(c5)
    db.flush()
    db.add_all([
        ComplaintEvent(
            complaint_id=c5.id,
            actor_user_id=demo_citizen.id,
            actor_role="citizen",
            event_type="submitted",
            title="Submitted to Sewerage & Drainage Wing",
            description="Registered under RJ26JMC0047881.",
            from_status="approved",
            to_status="submitted",
            officer_tier="Junior Engineer (Drainage), Hawa Mahal Zone",
            created_at=t5_sub,
        ),
        ComplaintEvent(
            complaint_id=c5.id,
            actor_user_id=demo_citizen.id,
            actor_role="citizen",
            event_type="citizen_confirmed_resolved",
            title="Issue Confirmed Sorted by Citizen",
            description="Citizen confirmed that the drainage blockage has been resolved.",
            from_status="in_progress",
            to_status="resolved",
            officer_tier="Junior Engineer (Drainage), Hawa Mahal Zone",
            created_at=t5_res,
        ),
    ])

    # ------------------------------------------------------------------
    # Additional Citizens' Complaints -> Realistic Ward Clusters & Watchlist Depth for /admin
    # ------------------------------------------------------------------
    other_cases_specs = [
        (
            priya,
            "मानसरोवर सेक्टर 3 में खंभा 18 स्ट्रीट लाइट बंद",
            "street_lighting",
            "IN-RJ-JAI-WARD-24",
            "Ward 24",
            "Mansarovar Sector 3 Park Corner, Near Shipra Path",
            "JMC_LIGHTING",
            je_lighting,
            "RJ26JMC0048501",
            now - timedelta(days=4, hours=6),
            3,
            1,
            1,
            True,
            True,
            "Executive Engineer (Electrical), Mansarovar",
        ),
        (
            rohit,
            "Kaveri Path Dark Stretch Near Community Center - Ward 24",
            "street_lighting",
            "IN-RJ-JAI-WARD-24",
            "Ward 24",
            "Kaveri Path Opposite Community Center, Mansarovar",
            "JMC_LIGHTING",
            je_lighting,
            "RJ26JMC0048772",
            now - timedelta(hours=38),
            3,
            0,
            1,
            False,
            False,
            "Junior Engineer (Electrical), Mansarovar",
        ),
        (
            sunita,
            "बड़ी चौपड़ के पास नाली जाम व जलभराव",
            "drainage_waterlogging",
            "IN-RJ-JAI-WARD-91",
            "Ward 91",
            "Badi Chaupar Main Market Lane, Hawa Mahal",
            "JMC_DRAINAGE",
            je_drainage,
            "RJ26JMC0049310",
            now - timedelta(days=3),
            2,
            1,
            1,
            False,
            True,
            "Executive Engineer (Drainage), Hawa Mahal",
        ),
        (
            rohit,
            "Broken Culvert Slab - Vidhyadhar Nagar Sector 2",
            "road_defects",
            "IN-RJ-JAI-WARD-110",
            "Ward 110",
            "Sector 2 Central Spine Road, Vidhyadhar Nagar",
            "JMC_CIVIL",
            nodal_vidhyadhar,
            "RJ26JMC0049880",
            now - timedelta(hours=10),
            7,
            0,
            0,
            False,
            False,
            "Zonal Grievance Nodal Officer, Vidhyadhar Nagar",
        ),
    ]

    ward24_repeat_complaint: Complaint | None = None
    for (
        usr,
        title,
        cat,
        ward_code,
        ward_lbl,
        addr,
        auth_code,
        off_user,
        ext_id,
        sub_at,
        sla_days,
        esc_lvl,
        rem_cnt,
        is_auto_esc,
        verified_img,
        tier_lbl,
    ) in other_cases_specs:
        d_txt = f"Formal statutory grievance for {cat} at {addr} ({ward_lbl})."
        c_case = _add_case_with_messages(
            db,
            user=usr,
            title=title,
            service_type=cat,
            description=d_txt,
            status=CaseStatus.SUBMITTED,
            created_at=sub_at,
            convo=[(title, sub_at - timedelta(minutes=2)), (f"Registered under {ext_id}.", sub_at)],
        )
        comp = Complaint(
            case_id=c_case.id,
            user_id=usr.id,
            category=cat,
            description_original=title,
            description_draft=d_txt,
            language_code="hi" if usr.email.startswith(("priya.", "sunita.")) else "en",
            location_address=addr,
            location_ward=ward_lbl,
            jurisdiction_id=jurisdictions[ward_code].id,
            authority_id=authorities[auth_code].id,
            channel_id=channel.id if channel else None,
            assigned_official_id=off_user.id,
            status=ComplaintStatus.SUBMITTED,
            approved_at=sub_at - timedelta(minutes=1),
            payload_checksum_sha256=_sha256_hex(d_txt),
            external_grievance_id=ext_id,
            submitted_at=sub_at,
            assigned_at=sub_at,
            expected_resolution_days=sla_days,
            expected_completion_date=sub_at + timedelta(days=sla_days),
            escalation_level=esc_lvl,
            escalated_at=(sub_at + timedelta(hours=25)) if esc_lvl > 0 else None,
            reminder_count=rem_cnt,
            assigned_officer_tier=tier_lbl,
            auto_escalated=is_auto_esc,
            auto_refiled_count=1 if is_auto_esc else 0,
            refiled_grievance_id=(f"{ext_id}181") if is_auto_esc else None,
            last_auto_escalation_at=(sub_at + timedelta(hours=25)) if is_auto_esc else None,
            next_auto_escalation_at=sub_at + timedelta(hours=24),
            has_evidence=verified_img,
            evidence_verified=verified_img,
            evidence_confidence=0.84 if verified_img else None,
        )
        db.add(comp)
        db.flush()
        db.add(
            ComplaintEvent(
                complaint_id=comp.id,
                actor_user_id=usr.id,
                actor_role="citizen",
                event_type="submitted",
                title="Submitted to Municipal Gateway",
                description=f"Registered under {ext_id}.",
                from_status="approved",
                to_status="submitted",
                officer_tier=tier_lbl,
                created_at=sub_at,
            )
        )
        if ward_code == "IN-RJ-JAI-WARD-24" and ward24_repeat_complaint is None:
            ward24_repeat_complaint = comp

    # 3. Seed an Open Show-Cause Accountability Notice for Official Inaction Watchlist
    if ward24_repeat_complaint is not None:
        db.add(
            OfficialAccountabilityNotice(
                official_id=je_lighting.id,
                issued_by_id=commissioner.id,
                complaint_id=ward24_repeat_complaint.id,
                jurisdiction_id=jurisdictions["IN-RJ-JAI-ZONE-MANSAROVAR"].id,
                notice_type=NoticeType.SHOW_CAUSE,
                status=NoticeStatus.OPEN,
                reason=(
                    "Multiple repeated streetlight complaints in Mansarovar Ward 24 remained unacknowledged "
                    "beyond 24 hours and breached the 3-day statutory SLA. Explain dispatch delay immediately."
                ),
                repeated_complaint_count_snapshot=3,
                created_at=now - timedelta(hours=6),
            )
        )

    # 4. Seed share tokens and realistic community upvotes across citizens
    all_complaints = db.scalars(
        select(Complaint).order_by(Complaint.submitted_at.asc().nullslast(), Complaint.created_at.asc())
    ).all()
    citizen_pool = [demo_citizen, priya, rohit, sunita]
    shareable_statuses = (
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.ACKNOWLEDGED,
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.RESOLVED,
        ComplaintStatus.CLOSED,
    )
    seeded_share_links: list[str] = []
    for idx, comp in enumerate(all_complaints):
        if comp.status not in shareable_statuses:
            continue
        if not comp.share_token:
            slug = (comp.external_grievance_id or str(comp.id)[:8]).lower()
            comp.share_token = f"demo-{slug}"
        # Give earlier/active complaints 1-3 upvotes from other citizens (never the owner)
        other_voters = [u for u in citizen_pool if u.id != comp.user_id]
        target_votes = max(0, min(len(other_voters), 3 - (idx % 4)))
        for voter in other_voters[:target_votes]:
            db.add(ComplaintUpvote(complaint_id=comp.id, user_id=voter.id))
        comp.upvote_count = target_votes
        if len(seeded_share_links) < 3 and comp.user_id != demo_citizen.id:
            seeded_share_links.append(f"/?issue={comp.share_token} (upvotes={target_votes})")

    db.commit()

    if seeded_share_links:
        print("Sample shared issue links (for testing as citizen@jansaarthi.in):")
        for link in seeded_share_links:
            print("  ", link)

    return {
        "users": db.query(User).count(),
        "cases": db.query(Case).count(),
        "complaints": db.query(Complaint).count(),
        "upvotes": db.query(ComplaintUpvote).count(),
        "events": db.query(ComplaintEvent).count(),
        "notifications": db.query(CitizenNotification).count(),
        "notices": db.query(OfficialAccountabilityNotice).count(),
    }


def main() -> None:
    with SessionLocal() as db:
        clear_database(db)
        counts = seed_demo_data(db)
    print("Database cleared and seeded with demo data:", counts)


if __name__ == "__main__":
    main()
