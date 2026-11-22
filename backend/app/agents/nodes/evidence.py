"""Evidence Quality & Computer Vision Agent Node."""

from app.agents.state import JanSarathiGraphState
from app.modules.vision.service import assess_image_quality


def cv_evidence_agent_node(state: JanSarathiGraphState) -> dict:
    """Evaluates uploaded civic evidence photos using OpenCV blur and illumination metrics.

    Reads:
        - raw_media_bytes: Image bytes if provided in current turn.
        - language_code: Preferred language.

    Writes:
        - evidence_quality: Quality metrics dictionary.
        - evidence_status: 'valid' | 'blurry' | 'too_dark' | 'rejected'.
        - reply_message: Feedback and retake instructions if evidence is invalid.
        - next_step: 'conversation_agent' if invalid, else 'gov_intelligence_agent'.
    """
    media_bytes = state.get("raw_media_bytes")
    lang = state.get("language_code", "hi")

    if not media_bytes:
        return {
            "has_evidence": False,
            "evidence_status": None,
            "next_step": "supervisor",
        }

    assessment = assess_image_quality(media_bytes)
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
            "extracted_entities": existing_entities,
            "reply_message": warning,
            "next_step": "wait_for_user_input",
        }

    return {
        "has_evidence": True,
        "evidence_status": "valid",
        "evidence_quality": quality_dict,
        "extracted_entities": existing_entities,
        "next_step": "supervisor",
    }
