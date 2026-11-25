"""Idempotent seed data for Jaipur Main Authority and Department/Zone Officials."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth.models import User, UserRole
from app.modules.cases.models import Case  # noqa: F401
from app.modules.complaints.models import Complaint  # noqa: F401
from app.modules.jurisdiction.models import Authority, Jurisdiction
from app.modules.jurisdiction.seed_data import seed_jaipur_registry


@dataclass(frozen=True)
class SeedOfficialSpec:
    email: str
    full_name: str
    password: str
    role: UserRole
    designation: str
    authority_code: str | None
    jurisdiction_code: str | None


PILOT_OFFICIAL_SPECS: tuple[SeedOfficialSpec, ...] = (
    SeedOfficialSpec(
        email="commissioner@jaipurmc.gov.in",
        full_name="Arvind Sharma",
        password="Commissioner@JMC2026",
        role=UserRole.AUTHORITY_ADMIN,
        designation="Municipal Commissioner & Main Grievance Authority",
        authority_code=None,
        jurisdiction_code="IN-RJ-JAI-JMC",
    ),
    SeedOfficialSpec(
        email="je.lighting.mansarovar@jaipurmc.gov.in",
        full_name="Rajesh Meena",
        password="Official@JMC2026",
        role=UserRole.OFFICIAL,
        designation="Junior Engineer (Electrical), Public Lighting Wing",
        authority_code="JMC_LIGHTING",
        jurisdiction_code="IN-RJ-JAI-ZONE-MANSAROVAR",
    ),
    SeedOfficialSpec(
        email="csi.sanitation.civillines@jaipurmc.gov.in",
        full_name="Sunita Verma",
        password="Official@JMC2026",
        role=UserRole.OFFICIAL,
        designation="Chief Sanitation Inspector, Health & Sanitation Wing",
        authority_code="JMC_SANITATION",
        jurisdiction_code="IN-RJ-JAI-ZONE-CIVILLINES",
    ),
    SeedOfficialSpec(
        email="je.civil.sanganer@jaipurmc.gov.in",
        full_name="Vikram Rathore",
        password="Official@JMC2026",
        role=UserRole.OFFICIAL,
        designation="Junior Engineer (Civil), Public Works Wing",
        authority_code="JMC_CIVIL",
        jurisdiction_code="IN-RJ-JAI-ZONE-SANGANER",
    ),
    SeedOfficialSpec(
        email="je.drainage.hawamahal@jaipurmc.gov.in",
        full_name="Pooja Agarwal",
        password="Official@JMC2026",
        role=UserRole.OFFICIAL,
        designation="Junior Engineer (Drainage), Sewerage Wing",
        authority_code="JMC_DRAINAGE",
        jurisdiction_code="IN-RJ-JAI-ZONE-HAWAMAHAL",
    ),
    SeedOfficialSpec(
        email="nodal.vidhyadhar@jaipurmc.gov.in",
        full_name="Mahesh Gupta",
        password="Official@JMC2026",
        role=UserRole.OFFICIAL,
        designation="Zonal Grievance Nodal Officer",
        authority_code=None,
        jurisdiction_code="IN-RJ-JAI-ZONE-VIDHYADHAR",
    ),
)


def seed_official_accounts(db: Session) -> list[User]:
    """Idempotently seed pilot government official and main authority accounts."""
    seed_jaipur_registry(db)

    authorities = {
        a.code: a for a in db.scalars(select(Authority)).all()
    }
    jurisdictions = {
        j.code: j for j in db.scalars(select(Jurisdiction)).all()
    }

    created_or_existing: list[User] = []
    for spec in PILOT_OFFICIAL_SPECS:
        user = db.scalar(select(User).where(User.email == spec.email.lower()))
        auth_obj = authorities.get(spec.authority_code) if spec.authority_code else None
        jur_obj = jurisdictions.get(spec.jurisdiction_code) if spec.jurisdiction_code else None

        if user is None:
            user = User(
                full_name=spec.full_name,
                email=spec.email.lower(),
                hashed_password=hash_password(spec.password),
                role=spec.role,
                designation=spec.designation,
                authority_id=auth_obj.id if auth_obj else None,
                jurisdiction_id=jur_obj.id if jur_obj else None,
                is_active=True,
            )
            db.add(user)
            db.flush()
        created_or_existing.append(user)

    db.commit()
    return created_or_existing


if __name__ == "__main__":
    with SessionLocal() as session:
        seeded = seed_official_accounts(session)
        print(f"Seeded {len(seeded)} official/authority accounts.")
