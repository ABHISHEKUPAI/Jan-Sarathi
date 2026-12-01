"""Intent Detection & Entity Extraction Agent Node."""

import re
from typing import Any
from app.agents.state import JanSarathiGraphState
from app.modules.assistant.category_schemas import get_required_fields_for_category
from app.modules.assistant.extractor import analyze_citizen_intent
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES

AMBIGUOUS_CORRIDORS: dict[str, dict[str, Any]] = {
    "mi road": {
        "triggers": ["mi road", "m.i. road", "एमआई रोड", "एम आई रोड", "एम.आई. रोड"],
        "options_hi": [
            "एमआई रोड उत्तर (अजमेरी गेट / किशनपोल - हेरिटेज नगर निगम)",
            "एमआई रोड दक्षिण (पांच बत्ती / सिविल लाइन्स - ग्रेटर नगर निगम)",
        ],
        "options_en": [
            "MI Road North (Ajmeri Gate / Kishanpole - JMC Heritage)",
            "MI Road South (Panch Batti / Civil Lines - JMC Greater)",
        ],
        "resolutions": {
            "1": {"ward": "68", "address": "MI Road (Ajmeri Gate, Heritage)"},
            "2": {"ward": "72", "address": "MI Road (Panch Batti, Greater)"},
            "heritage": {"ward": "68", "address": "MI Road (Heritage)"},
            "greater": {"ward": "72", "address": "MI Road (Greater)"},
            "ajmeri": {"ward": "68", "address": "MI Road (Ajmeri Gate, Heritage)"},
            "panch batti": {"ward": "72", "address": "MI Road (Panch Batti, Greater)"},
            "अजमेरी": {"ward": "68", "address": "MI Road (Ajmeri Gate, Heritage)"},
            "पांच बत्ती": {"ward": "72", "address": "MI Road (Panch Batti, Greater)"},
            "हेरिटेज": {"ward": "68", "address": "MI Road (Heritage)"},
            "ग्रेटर": {"ward": "72", "address": "MI Road (Greater)"},
        },
    },
    "tonk road": {
        "triggers": ["tonk road", "tonk phatak", "टोंक रोड", "टोंक फाटक"],
        "options_hi": [
            "टोंक रोड (गांधी नगर / बापू नगर - हेरिटेज क्षेत्र)",
            "टोंक रोड (नेहरू प्लेस / मालवीय नगर / सांगानेर - ग्रेटर क्षेत्र)",
        ],
        "options_en": [
            "Tonk Road (Gandhi Nagar / Bapu Nagar - JMC Heritage)",
            "Tonk Road (Nehru Place / Malviya Nagar - JMC Greater)",
        ],
        "resolutions": {
            "1": {"ward": "52", "address": "Tonk Road (Gandhi Nagar, Heritage)"},
            "2": {"ward": "74", "address": "Tonk Road (Malviya Nagar, Greater)"},
            "heritage": {"ward": "52", "address": "Tonk Road (Heritage)"},
            "greater": {"ward": "74", "address": "Tonk Road (Greater)"},
            "gandhi nagar": {"ward": "52", "address": "Tonk Road (Gandhi Nagar, Heritage)"},
            "malviya nagar": {"ward": "74", "address": "Tonk Road (Malviya Nagar, Greater)"},
            "गांधी नगर": {"ward": "52", "address": "Tonk Road (Gandhi Nagar, Heritage)"},
            "मालवीय नगर": {"ward": "74", "address": "Tonk Road (Malviya Nagar, Greater)"},
            "हेरिटेज": {"ward": "52", "address": "Tonk Road (Heritage)"},
            "ग्रेटर": {"ward": "74", "address": "Tonk Road (Greater)"},
        },
    },
}


_PROOF_DECLINE_RE = re.compile(
    r"\b(no|nope|nah|skip|proceed|continue|without\s+(photo|image|proof)|"
    r"no\s+(photo|image|proof)|draft|go\s+ahead)\b|"
    r"(नहीं|ना|कोई\s*फोटो\s*नहीं|फोटो\s*नहीं|बिना\s*फोटो|आगे\s*बढ़ें|ड्राफ्ट\s*बनाएं|nahi|nahin)",
    re.IGNORECASE,
)


def _is_proof_decline(text: str) -> bool:
    return bool(text and _PROOF_DECLINE_RE.search(text.strip()))


def intent_agent_node(state: JanSarathiGraphState) -> dict:
    """Classifies user intent, identifies grievance category, and extracts civic entities with slot memory."""
    raw_input = state.get("raw_input", "")
    messages = state.get("messages", [])
    history = [m.get("content", "") for m in messages if isinstance(m, dict) and m.get("content")]
    existing_entities = state.get("extracted_entities", {}).copy()
    was_ambiguous = state.get("is_ambiguous", False)
    active_corridor = state.get("active_corridor")

    # 1. Check if citizen is resolving a prior ambiguity prompt
    if was_ambiguous and active_corridor in AMBIGUOUS_CORRIDORS:
        corridor_info = AMBIGUOUS_CORRIDORS[active_corridor]
        raw_lower = raw_input.lower().strip()
        for trigger, res in corridor_info["resolutions"].items():
            if trigger in raw_lower:
                existing_entities["ward"] = res["ward"]
                existing_entities["address"] = res["address"]
                was_ambiguous = False
                break

    # 2. Run extraction using extractor
    analysis = analyze_citizen_intent(
        current_message=raw_input,
        case_history=history,
        existing_category=state.get("category"),
        existing_ward=existing_entities.get("ward"),
        existing_address=existing_entities.get("address"),
    )

    # 3. Check for Out-of-Boundary
    if analysis.is_out_of_boundary:
        return {
            "intent": "unsupported",
            "is_out_of_boundary": True,
            "language_code": analysis.language,
            "next_step": "out_of_boundary_agent",
        }

    # 4. Multi-turn slot memory accumulation
    category_switched = bool(
        analysis.category
        and state.get("category")
        and analysis.category != state.get("category")
    )
    if category_switched:
        existing_entities = {}
        if analysis.ward:
            existing_entities["ward"] = analysis.ward
        if analysis.address:
            existing_entities["address"] = analysis.address
        if analysis.pole_number:
            existing_entities["pole_number"] = analysis.pole_number
        for k, v in (analysis.category_fields or {}).items():
            if v is not None:
                existing_entities[k] = v
    else:
        if analysis.ward:
            existing_entities["ward"] = analysis.ward
        if analysis.address and not existing_entities.get("address"):
            existing_entities["address"] = analysis.address
        elif analysis.address and analysis.address not in existing_entities.get("address", ""):
            existing_entities["address"] = f"{existing_entities['address']}, {analysis.address}"
        if analysis.pole_number:
            existing_entities["pole_number"] = analysis.pole_number
        for k, v in (analysis.category_fields or {}).items():
            if v is not None:
                existing_entities[k] = v

    category = analysis.category or state.get("category")

    # 5. Check for geographic ambiguity across municipal borders
    is_ambiguous = was_ambiguous
    ambiguity_options: list[str] = []
    matched_corridor = None

    if not existing_entities.get("ward"):
        addr_lower = f"{existing_entities.get('address', '')} {raw_input}".lower()
        for corridor_key, corridor_info in AMBIGUOUS_CORRIDORS.items():
            triggers = corridor_info.get("triggers", [corridor_key])
            if any(t in addr_lower for t in triggers):
                is_ambiguous = True
                matched_corridor = corridor_key
                lang = analysis.language or state.get("language_code", "hi")
                ambiguity_options = (
                    corridor_info["options_hi"] if lang == "hi" else corridor_info["options_en"]
                )
                break

    # 6. Compute missing fields deterministically
    required_fields: list[str] = []
    missing_fields: list[str] = []

    if category and category in PILOT_CATEGORIES:
        category_info = PILOT_CATEGORIES[category]
        required_fields = list(
            dict.fromkeys(
                list(category_info.required_fields) + get_required_fields_for_category(category)
            )
        )

        for field in required_fields:
            if field == "description" and not raw_input and not history:
                missing_fields.append("description")
            elif field == "location_address" and not existing_entities.get("address"):
                missing_fields.append("location_address")
            elif field == "location_ward" and not existing_entities.get("ward"):
                missing_fields.append("location_ward")
            elif field not in ("description", "location_address", "location_ward") and not existing_entities.get(field):
                missing_fields.append(field)

    proof_declined = bool(state.get("proof_declined", False))
    if state.get("proof_prompted") and _is_proof_decline(raw_input):
        proof_declined = True
        if not category:
            category = state.get("category")
        if analysis.intent != "grievance_filing" and category:
            analysis.intent = "grievance_filing"

    # When processing a media upload turn, preserve the active conversation language
    # rather than letting the synthetic "[Photo Evidence Attached]: filename" text flip it.
    effective_lang = (
        state.get("language_code") or analysis.language or "hi"
        if state.get("raw_media_bytes")
        else (analysis.language or state.get("language_code", "hi"))
    )

    res = {
        "intent": analysis.intent,
        "category": category,
        "extracted_entities": existing_entities,
        "required_fields": required_fields,
        "missing_fields": missing_fields,
        "is_out_of_boundary": False,
        "is_ambiguous": is_ambiguous,
        "ambiguity_options": ambiguity_options,
        "active_corridor": matched_corridor or (active_corridor if is_ambiguous else None),
        "language_code": effective_lang,
        "proof_declined": proof_declined,
        "next_step": "conversation_agent" if missing_fields else "gov_intelligence_agent",
    }
    if category_switched:
        res["draft_description"] = None
        res["jurisdiction_resolved"] = False
        res["citizen_approved"] = False
        res["payload_checksum_sha256"] = None
        res["authority_name"] = None
        res["assigned_officer_tier"] = None
        res["first_appellate_authority"] = None
        res["proof_prompted"] = False
        res["proof_declined"] = False

    return res
