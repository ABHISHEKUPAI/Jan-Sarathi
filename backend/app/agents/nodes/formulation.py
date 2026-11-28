"""Complaint Formulation Agent Node."""

import hashlib
import json

from app.agents.state import JanSarathiGraphState
from app.modules.assistant.category_schemas import (
    build_structured_display_fields,
    format_category_specific_details,
)
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES


def formulation_node(state: JanSarathiGraphState) -> dict:
    """Drafts formal complaint payload and computes cryptographic SHA-256 consent checksum.

    Reads:
        - category, extracted_entities, authority_name, channel_name, expected_days.
        - language_code: 'hi' or 'en'.

    Writes:
        - draft_subject: Formal grievance subject title.
        - draft_description: Structured administrative complaint text.
        - payload_checksum_sha256: Canonical hash for citizen consent.
        - reply_message: Instructions asking citizen to review and approve.
        - next_step: 'human_approval_gate'.
    """
    category = state.get("category", "Grievance")
    lang = state.get("language_code", "hi")
    entities = state.get("extracted_entities", {})
    ward = entities.get("ward", "Not specified")
    address = entities.get("address", "Not specified")
    auth_name = state.get("authority_name", "Municipal Corporation")
    channel = state.get("channel_name", "Citizen Grievance Portal")
    expected_days = state.get("expected_days", 7)
    officer = state.get("assigned_officer_tier", "Grievance Redressal Officer")
    first_appellate = state.get("first_appellate_authority", "First Appellate Authority")
    helpline = state.get("control_room_helpline", "Dial 181")
    statute = state.get("statutory_act_clause", "Rajasthan Guaranteed Delivery of Public Services Act 2011")

    category_display = category
    if category in PILOT_CATEGORIES:
        category_display = (
            PILOT_CATEGORIES[category].name_hi
            if lang == "hi"
            else PILOT_CATEGORIES[category].name_en
        )

    structured_fields = build_structured_display_fields(category, entities, lang=lang)
    specific_block = format_category_specific_details(category, entities, lang=lang)
    specific_line = f"\n\n{specific_block}" if specific_block else ""

    # Construct formal legal draft grounded in Rajasthan Public Services Guarantee Act 2011
    if lang == "hi":
        draft_subject = f"शिकायत: {category_display} - वार्ड: {ward}, {address}"
        draft_description = (
            f"सेवा में, {officer}, {auth_name}।\n\n"
            f"विषय: {category_display} के संबंध में त्वरित कार्रवाई बाबत।\n\n"
            f"महोदय, राजस्थान लोक सेवा गारंटी अधिनियम 2011 की धारा 4 के प्रावधानों के तहत यह शिकायत दर्ज की जा रही है। "
            f"स्थान: {address} (वार्ड सं. {ward}) पर उक्त समस्या विद्यमान है।{specific_line} "
            f"नागरिक अधिकार पत्र एवं राज्य गारंटी के अनुसार निर्धारित समय-सीमा {expected_days} कार्य दिवस है। "
            f"अधिनियम के तहत निर्धारित अवधि में निराकरण न होने पर यह मामला प्रथम अपीलीय अधिकारी ({first_appellate}) के समक्ष स्वतः अपील हेतु पात्र होगा।\n\n"
            f"हेल्पलाइन / नियंत्रण कक्ष: {helpline}।"
        )
        reply = (
            f"आपकी शिकायत का वैधानिक प्रारूप तैयार है:\n\n"
            f"• विभाग: {auth_name}\n"
            f"• सक्षम अधिकारी (स्तर 1): {officer}\n"
            f"• सेवा गारंटी अवधि (SLA): {expected_days} कार्य दिवस\n"
            f"• प्रथम अपीलीय अधिकारी: {first_appellate}\n"
            f"• नियंत्रण कक्ष / हेल्पलाइन: {helpline}\n\n"
            f"विवरण:\n{draft_description}\n\n"
            f"कृपया इस विवरण की समीक्षा करें और 'अनुमोदन (Approve)' पर क्लिक करके इसे आधिकारिक पोर्टल पर जमा करने की स्वीकृति दें।"
        )
    else:
        draft_subject = f"Grievance: {category_display} - Ward: {ward}, {address}"
        draft_description = (
            f"To: {officer}, {auth_name}.\n\n"
            f"Subject: Urgent Redressal of {category_display}.\n\n"
            f"Sir/Madam, Under Section 4 of the Rajasthan Guaranteed Delivery of Public Services Act 2011, "
            f"this complaint is formally submitted regarding {category_display} at location: {address} (Ward: {ward}).{specific_line} "
            f"As per the official Citizen Charter, the statutory resolution SLA is {expected_days} working days. "
            f"Failure to resolve within the stipulated period shall be subject to statutory escalation to the designated "
            f"First Appellate Authority: {first_appellate}.\n\n"
            f"Control Room / Helpline: {helpline}."
        )
        reply = (
            f"Your formal complaint draft is ready for review:\n\n"
            f"• Authority: {auth_name}\n"
            f"• Designated Officer (Tier 1): {officer}\n"
            f"• Statutory SLA Commitment: {expected_days} working days\n"
            f"• First Appellate Authority: {first_appellate}\n"
            f"• Helpline: {helpline}\n\n"
            f"Draft Statement:\n{draft_description}\n\n"
            f"Please review this draft and confirm by approving submission to the official gateway."
        )

    # Compute canonical SHA-256 checksum for cryptographic consent
    payload_dict = {
        "category": category,
        "ward": ward,
        "address": address,
        "authority_name": auth_name,
        "first_appellate": first_appellate,
        "subject": draft_subject,
        "description": draft_description,
        "structured_fields": structured_fields,
    }
    canonical_json = json.dumps(payload_dict, sort_keys=True)
    checksum = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    return {
        "draft_subject": draft_subject,
        "draft_description": draft_description,
        "structured_fields": structured_fields,
        "payload_checksum_sha256": checksum,
        "reply_message": reply,
        "next_step": "human_approval_gate",
    }
