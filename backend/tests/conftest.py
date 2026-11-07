
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.knowledge_ingestion.index import ingest_all_approved_sources
from app.main import app
from app.modules.jurisdiction.seed_data import seed_jaipur_registry


@pytest.fixture
def test_engine():
    # Ensure a test database URL has been configured.
    if not settings.test_database_url:
        pytest.fail("TEST_DATABASE_URL is not configured")

    # Safety check: only allow the dedicated test database.
    test_url = make_url(settings.test_database_url)
    dev_url = make_url(settings.database_url)

    if test_url.database != "civicos_test":
        pytest.fail("Tests must use the civicos_test database")

    if test_url.database == dev_url.database:
        pytest.fail("Test database cannot be the development database")

    # Create a SQLAlchemy engine for the test database.
    engine = create_engine(
        settings.test_database_url,
        pool_pre_ping=True,
    )

    try:
        # Create all registered SQLAlchemy tables.
        Base.metadata.create_all(bind=engine)

        # Seed verified jurisdiction, authority registry and knowledge corpus for testing.
        with Session(engine) as session:
            seed_jaipur_registry(session)
            ingest_all_approved_sources(session)

        yield engine

    finally:
        # Remove test tables and close database connections.
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(test_engine):
    # Create a session factory connected to the test database.
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    # Replace the application's database dependency.
    def override_get_db():
        db = TestingSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def auth_headers(client):
    # Register a test user.
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": "caseuser@example.com",
            "password": "securepassword123",
        },
    )

    assert register_response.status_code == 201

    # Log in and obtain an access token.
    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "caseuser@example.com",
            "password": "securepassword123",
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    # Return the authorization header.
    return {
        "Authorization": f"Bearer {token}",
    }
