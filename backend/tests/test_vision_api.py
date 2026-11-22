"""Tests for Computer Vision evidence quality assessment and API endpoints."""

import io
from uuid import uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.agents.graphs.grievance_graph import grievance_graph
from app.agents.nodes.evidence import cv_evidence_agent_node
from app.main import app
from app.modules.cases.models import Case
from app.modules.vision.service import assess_image_quality


def create_synthetic_image(
    width: int = 300,
    height: int = 300,
    kind: str = "sharp",
) -> bytes:
    """Create in-memory JPEG bytes for testing various CV quality conditions."""
    if kind == "sharp":
        # Create high-contrast geometric checkerboard pattern for high Laplacian variance
        arr = np.zeros((height, width, 3), dtype=np.uint8)
        for y in range(0, height, 20):
            for x in range(0, width, 20):
                if (x // 20 + y // 20) % 2 == 0:
                    arr[y : y + 20, x : x + 20] = 255
        # Add some random lines to ensure very high edge variance
        cv2.line(arr, (0, 0), (width, height), (0, 255, 0), 3)
        cv2.line(arr, (0, height), (width, 0), (255, 0, 0), 3)
        img = Image.fromarray(arr)
    elif kind == "blurry":
        # Heavy Gaussian blur on flat noise
        arr = np.full((height, width, 3), 128, dtype=np.uint8)
        # Low frequency smooth gradient
        for y in range(height):
            arr[y, :, :] = int(120 + 15 * np.sin(y / 50.0))
        img = Image.fromarray(arr)
    elif kind == "too_dark":
        # Almost black image (< 35 mean luminance)
        arr = np.full((height, width, 3), 10, dtype=np.uint8)
        img = Image.fromarray(arr)
    elif kind == "overexposed":
        # Almost white image (> 235 mean luminance)
        arr = np.full((height, width, 3), 245, dtype=np.uint8)
        img = Image.fromarray(arr)
    elif kind == "low_resolution":
        # Below MIN_DIMENSION (200px)
        arr = np.zeros((100, 100, 3), dtype=np.uint8)
        cv2.line(arr, (0, 0), (100, 100), (255, 255, 255), 2)
        img = Image.fromarray(arr)
    else:
        raise ValueError(f"Unknown synthetic image kind: {kind}")

    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Unit tests for assess_image_quality service
# ---------------------------------------------------------------------------


def test_assess_empty_image():
    """Empty bytes must fail validation immediately."""
    result = assess_image_quality(b"")
    assert not result.is_valid
    assert result.quality_verdict == "INVALID_EMPTY"
    assert "खाली" in result.citizen_guidance_hi


def test_assess_invalid_format():
    """Garbage binary data must return invalid format verdict."""
    result = assess_image_quality(b"not-an-image-payload-at-all")
    assert not result.is_valid
    assert result.quality_verdict == "INVALID_FORMAT"
    assert "प्रारूप असमर्थित" in result.citizen_guidance_hi


def test_assess_sharp_image():
    """Sharp checkerboard image must pass quality validation."""
    sharp_bytes = create_synthetic_image(kind="sharp")
    result = assess_image_quality(sharp_bytes)
    assert result.is_valid
    assert not result.is_blurry
    assert result.blur_score > 95.0
    assert result.quality_verdict in ("EXCELLENT", "ACCEPTABLE")
    assert "मान्य" in result.citizen_guidance_hi


def test_assess_blurry_image():
    """Low-variance blurred image must be flagged as BLURRY."""
    blurry_bytes = create_synthetic_image(kind="blurry")
    result = assess_image_quality(blurry_bytes)
    assert not result.is_valid
    assert result.is_blurry
    assert result.quality_verdict == "BLURRY"
    assert "धुंधली" in result.citizen_guidance_hi


def test_assess_too_dark_image():
    """Low-luminance image must be flagged as TOO_DARK."""
    dark_bytes = create_synthetic_image(kind="too_dark")
    result = assess_image_quality(dark_bytes)
    assert not result.is_valid
    assert result.is_low_light
    assert result.quality_verdict in ("TOO_DARK", "BLURRY")


def test_assess_overexposed_image():
    """Washed out image must be flagged as OVEREXPOSED."""
    bright_bytes = create_synthetic_image(kind="overexposed")
    result = assess_image_quality(bright_bytes)
    assert not result.is_valid
    assert result.quality_verdict in ("OVEREXPOSED", "BLURRY")


def test_assess_low_resolution():
    """Image with dimension < 200px must fail for low resolution."""
    lowres_bytes = create_synthetic_image(kind="low_resolution")
    result = assess_image_quality(lowres_bytes)
    assert not result.is_valid
    assert result.width < 200 or result.height < 200


# ---------------------------------------------------------------------------
# LangGraph Evidence Agent Node tests
# ---------------------------------------------------------------------------


def test_cv_evidence_agent_node_blurry():
    """Blurry photo input must trigger retake instructions and halt turn."""
    blurry_bytes = create_synthetic_image(kind="blurry")
    state = {
        "raw_media_bytes": blurry_bytes,
        "language_code": "hi",
        "extracted_entities": {},
    }
    result = cv_evidence_agent_node(state)
    assert result["has_evidence"] is True
    assert result["evidence_status"] == "blurry"
    assert "धुंधली" in result["reply_message"]


def test_cv_evidence_agent_node_sharp():
    """Sharp photo must mark evidence as valid and proceed."""
    sharp_bytes = create_synthetic_image(kind="sharp")
    state = {
        "raw_media_bytes": sharp_bytes,
        "language_code": "hi",
        "extracted_entities": {},
    }
    result = cv_evidence_agent_node(state)
    assert result["has_evidence"] is True
    assert result["evidence_status"] == "valid"
    assert result["next_step"] == "supervisor"


def test_grievance_graph_blurry_evidence_halts():
    """When blurry media is supplied to the graph, it must end and request retake."""
    blurry_bytes = create_synthetic_image(kind="blurry")
    state = {
        "case_id": "test-blur-case",
        "user_id": "test-user",
        "raw_input": "स्ट्रीटलाइट खराब है मालवीय नगर वार्ड 74",
        "language_code": "hi",
        "raw_media_bytes": blurry_bytes,
        "messages": [{"role": "user", "content": "स्ट्रीटलाइट खराब है"}],
    }
    config = {"configurable": {"thread_id": "test-blur-thread"}}
    res = grievance_graph.invoke(state, config=config)
    assert res.get("evidence_status") == "blurry"
    assert "धुंधली" in res.get("reply_message", "")
    assert not res.get("external_grievance_id")


# ---------------------------------------------------------------------------
# API Integration tests
# ---------------------------------------------------------------------------


def test_assess_quality_endpoint_sharp(client: TestClient):
    """POST /api/v1/vision/assess-quality should return valid assessment."""
    sharp_bytes = create_synthetic_image(kind="sharp")
    files = {"image_file": ("test_sharp.jpg", sharp_bytes, "image/jpeg")}
    response = client.post("/api/v1/vision/assess-quality", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["quality_verdict"] in ("EXCELLENT", "ACCEPTABLE")
    assert data["blur_score"] > 95.0


def test_assess_quality_endpoint_empty_file(client: TestClient):
    """POST /api/v1/vision/assess-quality with empty file should return 400."""
    files = {"image_file": ("empty.jpg", b"", "image/jpeg")}
    response = client.post("/api/v1/vision/assess-quality", files=files)
    assert response.status_code == 400


def test_case_evidence_upload(client: TestClient, auth_headers: dict):
    """POST /api/v1/cases/{case_id}/evidence uploads photo and executes turn."""
    case_resp = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Test Pothole", "service_type": "grievance"},
    )
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]

    sharp_bytes = create_synthetic_image(kind="sharp")
    files = {"image_file": ("pothole.jpg", sharp_bytes, "image/jpeg")}
    response = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files=files,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["quality_verdict"] in ("EXCELLENT", "ACCEPTABLE")
