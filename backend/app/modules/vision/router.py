"""API Router for computer vision evidence analysis."""

import re
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limiter import heavy_media_limiter
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.vision.schemas import CivicDefectVerification, ImageQualityAssessment
from app.modules.vision.service import assess_image_quality, verify_civic_defect

router = APIRouter(tags=["Evidence & Computer Vision"])


@router.post(
    "/vision/assess-quality",
    response_model=ImageQualityAssessment,
    summary="Validate image sharpness, illumination, and EXIF metadata using OpenCV",
    dependencies=[Depends(heavy_media_limiter)],
)
async def assess_image_endpoint(
    image_file: UploadFile = File(..., description="Evidence image file in JPG or PNG format"),
    category: str | None = Query(
        None,
        description="Optional civic category (e.g. street_lighting allows dark night-time street scenes)",
    ),
) -> ImageQualityAssessment:
    """Pre-flight quality validation for civic evidence photos."""
    content = await image_file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty",
        )

    assessment = assess_image_quality(content, category=category)
    return assessment


@router.post(
    "/vision/verify-defect",
    response_model=CivicDefectVerification,
    summary="Verify if photographic evidence matches a specific civic category",
    dependencies=[Depends(heavy_media_limiter)],
)
async def verify_defect_endpoint(
    image_file: UploadFile = File(..., description="Evidence image file in JPG or PNG format"),
    category: str | None = Query(None, description="Target civic category (e.g. road_defects, street_lighting, sanitation_garbage)"),
) -> CivicDefectVerification:
    """Evaluates civic defect visual patterns, contours, and color profiles."""
    content = await image_file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty",
        )

    verification = verify_civic_defect(content, category=category)
    return verification


@router.post(
    "/cases/{case_id}/evidence",
    response_model=ImageQualityAssessment,
    summary="Upload and inspect evidence photo attached to a case",
    dependencies=[Depends(heavy_media_limiter)],
)
async def upload_case_evidence(
    case_id: UUID,
    image_file: UploadFile = File(..., description="Photograph of the civic problem"),
    language: str | None = Query(None, description="Active conversation language ('en' or 'hi')"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImageQualityAssessment:
    """Uploads evidence for an active citizen case and performs OpenCV quality pre-check."""
    case = db.get(Case, case_id)
    if case is None or case.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    content = await image_file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty",
        )

    assessment = assess_image_quality(content, category=case.service_type)

    # Pass evidence into LangGraph StateGraph turn to assess quality & extract metadata
    from app.agents.service import execute_agentic_case_turn

    effective_lang = (language or getattr(current_user, "preferred_language", "hi") or "hi").lower()
    if not effective_lang.startswith("hi"):
        recent_msgs = db.scalars(
            select(Message.content)
            .where(Message.case_id == case_id)
            .order_by(Message.created_at.desc())
            .limit(4)
        ).all()
        if any(re.search(r"[\u0900-\u097F]", msg or "") for msg in recent_msgs):
            effective_lang = "hi"

    turn_input = (
        f"[फ़ोटो साक्ष्य संलग्न]: {image_file.filename}"
        if effective_lang.startswith("hi")
        else f"[Photo Evidence Attached]: {image_file.filename}"
    )
    execute_agentic_case_turn(
        db=db,
        user=current_user,
        case_id=case_id,
        user_input=turn_input,
        raw_media_bytes=content,
        language_code="hi" if effective_lang.startswith("hi") else "en",
    )

    return assessment
