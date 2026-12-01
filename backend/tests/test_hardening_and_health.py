"""Tests for production hardening, rate limiting, and deep health check diagnostics."""

import time
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.rate_limiter import SlidingWindowRateLimiter, global_limiter
from app.db.session import get_db
from app.main import app


@pytest.fixture(autouse=True)
def clean_rate_limits():
    """Ensure rate limiter state is reset before and after every test."""
    global_limiter.reset()
    yield
    global_limiter.reset()


def test_sliding_window_rate_limiter_logic():
    """Unit test for thread-safe in-memory sliding window algorithm."""
    limiter = SlidingWindowRateLimiter()
    ident = "client_test_1"

    # Allow 3 requests in a 10-second window
    for _ in range(3):
        res = limiter.check(ident, max_requests=3, window_seconds=10)
        assert res.allowed is True
        assert res.retry_after == 0

    # 4th request must be rejected with positive retry_after
    res_rejected = limiter.check(ident, max_requests=3, window_seconds=10)
    assert res_rejected.allowed is False
    assert res_rejected.retry_after > 0

    # Reset identifier and verify immediate allowance
    limiter.reset(ident)
    res_after_reset = limiter.check(ident, max_requests=3, window_seconds=10)
    assert res_after_reset.allowed is True


def test_deep_health_check_healthy(client: TestClient):
    """Verify deep health check endpoint reports status of all critical subsystems."""
    for path in ["/health", "/api/v1/health"]:
        response = client.get(path)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "healthy"
        assert data["application"] == "JanSaarthi"
        assert "timestamp" in data

        components = data["components"]
        assert components["database"]["status"] == "ok"
        assert isinstance(components["database"]["latency_ms"], (int, float))
        assert components["langgraph_multi_agent"]["status"] == "ok"
        assert "intent_agent" in components["langgraph_multi_agent"]["nodes"]
        assert "submission_agent" in components["langgraph_multi_agent"]["nodes"]
        assert components["computer_vision"]["status"] == "ok"
        assert components["whisper_asr"]["status"] == "ok"
        assert components["real_time_streaming"]["status"] == "ok"


def test_deep_health_check_database_down(client: TestClient):
    """Verify health endpoint returns 503 Service Unavailable when DB is unreachable."""
    mock_db = MagicMock()
    mock_db.execute.side_effect = RuntimeError("Database connection timed out")

    def broken_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = broken_get_db
    try:
        response = client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["components"]["database"]["status"] == "error"
        assert data["components"]["database"]["latency_ms"] is None
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_endpoint_rate_limiting_enforcement(client: TestClient):
    """Verify that exceeding rate limit triggers HTTP 429 with Retry-After header."""
    # Create minimal 1x1 test image
    import io
    from PIL import Image

    img = Image.new("RGB", (100, 100), color=(128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    img_bytes = buf.getvalue()

    # heavy_media_limiter allows 15 requests per 60 seconds
    for _ in range(15):
        resp = client.post(
            "/api/v1/vision/assess-quality",
            files={"image_file": ("test.jpg", img_bytes, "image/jpeg")},
        )
        assert resp.status_code in (200, 400)  # Allowed through limiter

    # 16th request must exceed limit and return 429
    blocked_resp = client.post(
        "/api/v1/vision/assess-quality",
        files={"image_file": ("test.jpg", img_bytes, "image/jpeg")},
    )
    assert blocked_resp.status_code == 429
    assert "Retry-After" in blocked_resp.headers
    assert int(blocked_resp.headers["Retry-After"]) > 0
    assert "Rate limit exceeded" in blocked_resp.json()["detail"]


def test_settings_start_without_env_file_or_secret_keys(monkeypatch: pytest.MonkeyPatch):
    """Verify backend configuration loads safely when .env and external API keys are absent."""
    from app.core.config import Settings

    for var in ("DATABASE_URL", "TEST_DATABASE_URL", "SECRET_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    cfg = Settings(_env_file=None)
    assert cfg.database_url.startswith("postgresql+psycopg://")
    assert len(cfg.secret_key) >= 32
    assert cfg.groq_api_key is None

    # Also verify blank env strings fall back cleanly
    monkeypatch.setenv("DATABASE_URL", "   ")
    monkeypatch.setenv("SECRET_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    cfg_blank = Settings(_env_file=None)
    assert cfg_blank.database_url.startswith("postgresql+psycopg://")
    assert len(cfg_blank.secret_key) >= 32
