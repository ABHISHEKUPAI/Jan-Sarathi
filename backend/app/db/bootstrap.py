"""Idempotent startup database bootstrap for containerized and fresh deployments."""

import logging
import sys
import time
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

import app.modules.cases.models
import app.modules.jurisdiction.models
import app.modules.knowledge.models  # noqa: F401
from app.db.session import SessionLocal, engine
from app.knowledge_ingestion.index import ingest_all_approved_sources
from app.modules.admin.seed_data import seed_official_accounts
from app.modules.auth.models import User
from app.modules.complaints.models import Complaint
from app.modules.jurisdiction.seed_data import seed_jaipur_registry

logger = logging.getLogger(__name__)


def wait_for_database(max_attempts: int = 30, delay_seconds: float = 1.0) -> None:
    """Block until PostgreSQL accepts connections."""
    last_error: SQLAlchemyError | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except SQLAlchemyError as exc:
            last_error = exc
            logger.info(
                "Waiting for PostgreSQL (%d/%d): %s",
                attempt,
                max_attempts,
                exc,
            )
            time.sleep(delay_seconds)
    raise RuntimeError(f"Database unavailable after {max_attempts} attempts") from last_error


def _ensure_scripts_importable() -> None:
    backend_root = str(Path(__file__).resolve().parents[2])
    if backend_root not in sys.path:
        sys.path.insert(0, backend_root)


def bootstrap_database() -> None:
    """Seed baseline registry, RAG corpus, officials, and initial demo data if empty."""
    wait_for_database()
    with SessionLocal() as db:
        seed_jaipur_registry(db)
        ingest_all_approved_sources(db)
        seed_official_accounts(db)

        has_complaints = db.scalar(select(Complaint.id).limit(1)) is not None
        has_demo_citizen = (
            db.scalar(select(User.id).where(User.email == "citizen@jansaarthi.in"))
            is not None
        )
        if not has_complaints and not has_demo_citizen:
            _ensure_scripts_importable()
            from scripts.reset_and_seed_demo import seed_demo_data

            counts = seed_demo_data(db)
            logger.info("Seeded initial demo database state: %s", counts)
        else:
            logger.info("Verified baseline registry, corpus, and official accounts.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if "--wait-only" in sys.argv:
        wait_for_database()
    else:
        bootstrap_database()
