"""Evidence Quality & Computer Vision Agent Node."""

from app.agents.state import JanSarathiGraphState
from app.modules.vision.service import assess_image_quality, verify_civic_defect


def cv_evidence_agent_node(state: JanSarathiGraphState) -> dict:
    """Evaluates uploaded civic evidence photos using OpenCV quality and defect verification.

    Reads:
        - raw_media_bytes: Image bytes if provided in current turn.
        - language_code: Preferred language.
        - category: Grievance category if detected.

    Writes:
        - evidence_quality: Quality metrics dictionary.
        - evidence_status: 'valid' | 'blurry' | 'too_dark' | 'defect_unverified' | etc.
        - defect_verified: True if visual defect patterns match claimed category.
        - defect_confidence: Confidence score between 0.0 and 1.0.
        - defect_details: Visual feature extraction dictionary.
        - reply_message: Feedback and retake instructions if evidence is invalid or mismatched.
        - next_step: 'wait_for_user_input' if invalid/mismatched, else 'supervisor'.
    """
    media_bytes = state.get("raw_media_bytes")
    lang = state.get("language_code", "hi")

    if not media_bytes:
        return {
            "has_evidence": False,
            "evidence_status": None,
            "next_step": "supervisor",
        }

    # 1. Quality & Blur Assessment
    category = state.get("category")
    assessment = assess_image_quality(media_bytes, category=category)
    quality_dict = assessment.model_dump()

    existing_entities = state.get("extracted_entities", {}).copy()
    if assessment.has_exif_gps and assessment.gps_latitude and assessment.gps_longitude:
        existing_entities["gps_lat"] = assessment.gps_latitude
        existing_entities["gps_lon"] = assessment.gps_longitude

    if not assessment.is_valid:
        guidance = assessment.citizen_guidance_hi if lang == "hi" else assessment.citizen_guidance_en
        warning = (
            f"अपलोड की गई फ़ोटो की गुणवत्ता समस्या निवारण हेतु अपर्याप्त है ({assessment.quality_verdict}):\n\n"
            f"• {guidance}\n\n"
            "कृपया एक स्पष्ट एवं पर्याप्त रोशनी वाली फ़ोटो अपलोड करें।"
            if lang == "hi"
            else f"The uploaded photo does not meet clarity standards for civic inspection ({assessment.quality_verdict}):\n\n"
            f"• {guidance}\n\n"
            "Please upload a clearer, well-lit photograph."
        )
        return {
            "has_evidence": True,
            "evidence_status": assessment.quality_verdict.lower(),
            "evidence_quality": quality_dict,
            "defect_verified": False,
            "defect_confidence": 0.0,
            "defect_details": None,
            "extracted_entities": existing_entities,
            "reply_message": warning,
            "next_step": "wait_for_user_input",
        }

    # 2. Defect Verification & Confidence Scoring
    defect_check = verify_civic_defect(media_bytes, category=category)
    defect_dict = defect_check.model_dump()

    # If category is known and the image exhibits mismatch or insufficient signals
    if category and defect_check.verification_verdict in ("MISMATCH", "INSUFFICIENT_SIGNALS") and defect_check.confidence_score < 0.35:
        explanation = defect_check.explanation_hi if lang == "hi" else defect_check.explanation_en
        warning = (
            f"फ़ोटो सत्यापन में समस्या आई:\n\n"
            f"• {explanation}\n\n"
            f"कृपया समस्या स्थल ({category}) की स्पष्ट फ़ोटो अपलोड करें या विवरण लिखकर पुष्टि करें।"
            if lang == "hi"
            else f"Defect verification alert:\n\n"
            f"• {explanation}\n\n"
            f"Please upload a photo showing the {category} defect or confirm with additional text details."
        )
        return {
            "has_evidence": True,
            "evidence_status": "defect_unverified",
            "evidence_quality": quality_dict,
            "defect_verified": False,
            "defect_confidence": defect_check.confidence_score,
            "defect_details": defect_dict,
            "extracted_entities": existing_entities,
            "reply_message": warning,
            "next_step": "wait_for_user_input",
        }

    # If category was not yet detected, infer category if confidence is strong
    detected_cat = defect_check.detected_category
    inferred_category = category or (detected_cat if defect_check.confidence_score >= 0.55 else None)

    return {
        "has_evidence": True,
        "evidence_status": "valid",
        "evidence_quality": quality_dict,
        "defect_verified": defect_check.defect_detected,
        "defect_confidence": defect_check.confidence_score,
        "defect_details": defect_dict,
        "category": inferred_category,
        "extracted_entities": existing_entities,
        "next_step": "supervisor",
    }
