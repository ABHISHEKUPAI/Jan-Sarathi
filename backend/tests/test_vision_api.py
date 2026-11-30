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
from app.modules.vision.service import assess_image_quality, verify_civic_defect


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
    elif kind == "road_pothole":
        # Dark asphalt road with elliptical cavity and crack lines
        arr = np.full((height, width, 3), 90, dtype=np.uint8)
        cv2.ellipse(arr, (width // 2, height // 2), (60, 40), 30, 0, 360, (25, 25, 25), -1)
        cv2.line(arr, (width // 2 - 40, height // 2), (width // 4, height // 2 + 30), (10, 10, 10), 3)
        cv2.line(arr, (width // 2 + 30, height // 2), (3 * width // 4, height // 2 - 20), (10, 10, 10), 3)
        cv2.circle(arr, (width // 4, 3 * height // 4), 12, (30, 30, 30), -1)
        img = Image.fromarray(arr)
    elif kind == "garbage_pile":
        # Colorful fragmented trash heap covering the scene
        arr = np.zeros((height, width, 3), dtype=np.uint8)
        colors = [(220, 20, 20), (20, 200, 20), (20, 20, 220), (240, 220, 20), (200, 100, 20), (255, 100, 255), (100, 255, 255)]
        for i in range(50):
            cx = (i * 37) % width
            cy = (i * 53) % height
            r = 15 + (i * 7) % 25
            c = colors[i % len(colors)]
            cv2.circle(arr, (cx, cy), r, c, -1)
            cv2.rectangle(arr, (cx - 10, cy - 10), (cx + 10, cy + 10), (40, 40, 40), 2)
        img = Image.fromarray(arr)
    elif kind == "streetlight_pole":
        # Twilight background with tall vertical metallic pole and light fixture
        arr = np.full((height, width, 3), 45, dtype=np.uint8)
        cv2.rectangle(arr, (width // 2 - 12, 30), (width // 2 + 12, height - 10), (180, 180, 180), -1)
        cv2.line(arr, (width // 2, 50), (width // 2 + 65, 40), (200, 200, 200), 5)
        cv2.circle(arr, (width // 2 + 65, 40), 16, (240, 240, 180), -1)
        img = Image.fromarray(arr)
    elif kind == "selfie_portrait":
        # Peach skin tone in PIL RGB with facial features (hair, eyes, eyebrows, mouth)
        arr = np.full((height, width, 3), (220, 160, 120), dtype=np.uint8)
        arr[0:70, :] = (40, 30, 20)
        cv2.circle(arr, (100, 130), 12, (20, 20, 20), -1)
        cv2.circle(arr, (200, 130), 12, (20, 20, 20), -1)
        cv2.line(arr, (80, 110), (120, 110), (20, 20, 20), 4)
        cv2.line(arr, (180, 110), (220, 110), (20, 20, 20), 4)
        cv2.line(arr, (110, 210), (190, 210), (180, 40, 40), 5)
        img = Image.fromarray(arr)
    elif kind == "blank_sheet":
        # Plain flat surface with no edges
        arr = np.full((height, width, 3), 215, dtype=np.uint8)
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


# ---------------------------------------------------------------------------
# Civic Defect Verification Tests
# ---------------------------------------------------------------------------


def test_verify_defect_empty_and_invalid():
    """Empty or garbage bytes should fail defect verification."""
    empty_res = verify_civic_defect(b"")
    assert not empty_res.defect_detected
    assert empty_res.verification_verdict == "INVALID_IMAGE"

    invalid_res = verify_civic_defect(b"bad-bytes")
    assert not invalid_res.defect_detected
    assert invalid_res.verification_verdict == "INVALID_FORMAT"


def test_verify_road_pothole_defect():
    """Asphalt image with cavity and cracks should verify as road_defects."""
    pothole_bytes = create_synthetic_image(kind="road_pothole")
    res = verify_civic_defect(pothole_bytes, category="road_defects")
    assert res.defect_detected is True
    assert res.confidence_score >= 0.55
    assert res.verification_verdict == "VERIFIED"
    assert res.detected_category == "road_defects"


def test_verify_garbage_pile_defect():
    """Multicolored debris heap should verify as sanitation_garbage."""
    garbage_bytes = create_synthetic_image(kind="garbage_pile")
    res = verify_civic_defect(garbage_bytes, category="sanitation_garbage")
    assert res.defect_detected is True
    assert res.confidence_score >= 0.55
    assert res.verification_verdict == "VERIFIED"
    assert res.detected_category == "sanitation_garbage"


def test_verify_streetlight_pole_defect():
    """Vertical metallic pole and lamp fixture should verify as street_lighting."""
    light_bytes = create_synthetic_image(kind="streetlight_pole")
    res = verify_civic_defect(light_bytes, category="street_lighting")
    assert res.defect_detected is True
    assert res.confidence_score >= 0.55
    assert res.verification_verdict == "VERIFIED"
    assert res.detected_category == "street_lighting"


def test_verify_selfie_rejection():
    """Skin-tone dominated image must be flagged as MISMATCH."""
    selfie_bytes = create_synthetic_image(kind="selfie_portrait")
    res = verify_civic_defect(selfie_bytes, category="road_defects")
    assert res.defect_detected is False
    assert res.confidence_score <= 0.25
    assert res.verification_verdict == "MISMATCH"
    assert "पोर्ट्रेट" in res.explanation_hi or "व्यक्ति" in res.explanation_hi


def test_verify_blank_sheet_rejection():
    """Featureless plain surface must return INSUFFICIENT_SIGNALS."""
    blank_bytes = create_synthetic_image(kind="blank_sheet")
    res = verify_civic_defect(blank_bytes, category="road_defects")
    assert res.defect_detected is False
    assert res.confidence_score <= 0.25
    assert res.verification_verdict == "INSUFFICIENT_SIGNALS"


def test_cv_evidence_agent_node_defect_verified():
    """Agent node should verify matching defect and set defect_verified=True."""
    pothole_bytes = create_synthetic_image(kind="road_pothole")
    state = {
        "raw_media_bytes": pothole_bytes,
        "category": "road_defects",
        "language_code": "hi",
        "extracted_entities": {},
    }
    result = cv_evidence_agent_node(state)
    assert result["has_evidence"] is True
    assert result["evidence_status"] == "valid"
    assert result["defect_verified"] is True
    assert result["defect_confidence"] >= 0.55


def test_cv_evidence_agent_node_selfie_halts():
    """Uploading a selfie for a pothole case should flag defect_unverified."""
    selfie_bytes = create_synthetic_image(kind="selfie_portrait")
    state = {
        "raw_media_bytes": selfie_bytes,
        "category": "road_defects",
        "language_code": "hi",
        "extracted_entities": {},
    }
    result = cv_evidence_agent_node(state)
    assert result["has_evidence"] is True
    assert result["evidence_status"] == "defect_unverified"
    assert result["defect_verified"] is False
    assert "फ़ोटो सत्यापन में समस्या आई" in result["reply_message"]


def test_verify_defect_endpoint_api(client: TestClient):
    """POST /api/v1/vision/verify-defect should return verification result."""
    pothole_bytes = create_synthetic_image(kind="road_pothole")
    files = {"image_file": ("pothole.jpg", pothole_bytes, "image/jpeg")}
    response = client.post("/api/v1/vision/verify-defect?category=road_defects", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["defect_detected"] is True
    assert data["confidence_score"] >= 0.55
    assert data["verification_verdict"] == "VERIFIED"


def test_verify_defect_endpoint_empty_file(client: TestClient):
    """POST /api/v1/vision/verify-defect with empty file should return 400."""
    files = {"image_file": ("empty.jpg", b"", "image/jpeg")}
    response = client.post("/api/v1/vision/verify-defect", files=files)
    assert response.status_code == 400


def _create_dark_street_image(width: int = 300, height: int = 300) -> bytes:
    """Create a dark night-time street scene with a visible streetlight pole silhouette."""
    arr = np.full((height, width, 3), 12, dtype=np.uint8)
    # Faint road/horizon gradient and pole silhouette
    arr[height // 2 :, :, :] = 18
    cv2.rectangle(arr, (width // 2 - 4, 40), (width // 2 + 4, height - 20), (45, 45, 45), -1)
    cv2.rectangle(arr, (width // 2 - 4, 40), (width // 2 + 35, 52), (55, 55, 55), -1)
    # Distant faint window/ambient light dot
    cv2.circle(arr, (width // 4, height // 2 - 15), 5, (70, 70, 50), -1)
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_assess_dark_street_lighting_allowed():
    """Night-time dark street photo should pass quality checks for street_lighting."""
    dark_street_bytes = _create_dark_street_image()

    # Still rejected for non-lighting categories
    non_lighting = assess_image_quality(dark_street_bytes, category="road_defects")
    assert not non_lighting.is_valid
    assert non_lighting.is_low_light

    # Accepted for street_lighting
    lighting = assess_image_quality(dark_street_bytes, category="street_lighting")
    assert lighting.is_valid
    assert lighting.is_low_light
    assert lighting.quality_verdict in ("EXCELLENT", "ACCEPTABLE")

    # Pitch-black / lens-covered frame must still be rejected even for street_lighting
    pitch_black = np.zeros((300, 300, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(pitch_black).save(buf, format="JPEG", quality=92)
    black_result = assess_image_quality(buf.getvalue(), category="street_lighting")
    assert not black_result.is_valid


def test_cv_evidence_agent_node_dark_street_lighting():
    """Evidence agent node should allow dark street photos for street_lighting complaints."""
    dark_street_bytes = _create_dark_street_image()
    state = {
        "raw_media_bytes": dark_street_bytes,
        "category": "street_lighting",
        "language_code": "en",
        "extracted_entities": {},
    }
    result = cv_evidence_agent_node(state)
    assert result["has_evidence"] is True
    assert result["evidence_status"] == "valid"
    assert result["next_step"] == "supervisor"


