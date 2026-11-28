"""Intent classification and entity extraction for citizen assistance dialogues."""

import re
from dataclasses import dataclass, field
from typing import Any

from app.modules.assistant.category_schemas import (
    extract_category_fields,
    get_required_fields_for_category,
)


@dataclass
class ExtractedEntities:
    intent: str  # "informational" | "grievance_filing" | "unsupported"
    category: str | None = None
    ward: str | None = None
    address: str | None = None
    pole_number: str | None = None
    category_fields: dict[str, Any] = field(default_factory=dict)
    is_out_of_boundary: bool = False
    language: str = "en"
    missing_fields: list[str] = field(default_factory=list)


CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "street_lighting": [
        "street light",
        "streetlight",
        "street lights",
        "street lamp",
        "light pole",
        "lamp post",
        "dark pole",
        "dark street",
        "broken light",
        "lighting",
        "flickering light",
        "स्ट्रीट लाइट",
        "खंभा",
        "लाइट",
        "बत्ती",
        "रोशनी",
    ],
    "sanitation_garbage": [
        "garbage",
        "trash",
        "waste",
        "kachra",
        "safai",
        "sweeping",
        "dead animal",
        "carcass",
        "hooper",
        "tipper",
        "dump",
        "कचरा",
        "सफाई",
        "कचरे",
        "कूड़ा",
        "मृत पशु",
    ],
    "road_defects": [
        "pothole",
        "road",
        "sadak",
        "gaddha",
        "asphalt",
        "pavement",
        "crater",
        "road cavity",
        "गड्ढा",
        "सड़क",
        "गड्ढे",
        "सड़क मरम्मत",
    ],
    "drainage_waterlogging": [
        "drain",
        "drainage",
        "waterlogging",
        "water logging",
        "naali",
        "nala",
        "choked drain",
        "clogged drain",
        "gutter",
        "sewage",
        "manhole",
        "नाली",
        "जलभराव",
        "सीवर",
        "नाला",
    ],
    "water_supply": [
        "water supply",
        "no water",
        "drinking water",
        "contaminated water",
        "dirty water",
        "water leak",
        "pipeline",
        "water issue",
        "water problem",
        "low pressure",
        "jal board",
        "phed",
        "paani",
        "पानी",
        "पेयजल",
        "पाइपलाइन",
        "जलदाय",
        "गंदा पानी",
        "नल",
    ],
}

OUT_OF_BOUNDARY_KEYWORDS: list[str] = [
    "delhi",
    "mumbai",
    "bangalore",
    "bengaluru",
    "hyderabad",
    "pune",
    "kolkata",
    "chennai",
    "ahmedabad",
    "gurgaon",
    "noida",
    "maharashtra",
    "uttar pradesh",
    "madhya pradesh",
    "punjab",
    "haryana",
    "दिल्ली",
    "नई दिल्ली",
    "मुंबई",
    "बेंगलुरु",
    "बैंगलोर",
    "हैदराबाद",
    "पुणे",
    "कोलकाता",
    "चेन्नई",
    "अहमदाबाद",
    "गुड़गांव",
    "गुरुग्राम",
    "नोएडा",
    "महाराष्ट्र",
    "उत्तर प्रदेश",
    "मध्य प्रदेश",
    "पंजाब",
    "हरियाणा",
]

KNOWN_AREAS: list[str] = [
    "mansarovar",
    "vaishali nagar",
    "malviya nagar",
    "civil lines",
    "amer",
    "sanganer",
    "jagatpura",
    "c-scheme",
    "raja park",
    "tonk road",
    "vidhyadhar nagar",
    "murlipura",
    "jhotwara",
    "bapu nagar",
    "shastri nagar",
    "sodala",
    "gopalpura",
    "durgapura",
    "pratap nagar",
    "ajmer road",
    "मानसरोवर",
    "वैशाली नगर",
    "मालवीय नगर",
    "सिविल लाइन्स",
    "सांगानेर",
    "जगतपुरा",
    "प्रताप नगर",
]


def extract_ward(text: str) -> str | None:
    """Extract municipal ward number if present."""
    match = re.search(r"(?:ward|वार्ड)\s*(?:no\.?|number|संख्या)?\s*([0-9]{1,3})", text, re.IGNORECASE)
    if match:
        return f"Ward {match.group(1)}"
    match_rev = re.search(r"\b([0-9]{1,3})\s*(?:ward|वार्ड)\b", text, re.IGNORECASE)
    if match_rev:
        return f"Ward {match_rev.group(1)}"
    return None


def extract_pole_number(text: str) -> str | None:
    """Extract streetlight pole number."""
    match = re.search(r"(?:pole|खंभा|खम्भा)\s*(?:no\.?|number|संख्या|#)?\s*([A-Za-z0-9\-_/]+)", text, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def extract_address_and_area(text: str) -> str | None:
    """Extract identifiable address or neighborhood."""
    text_lower = text.lower()
    matched_areas: list[str] = []

    for area in KNOWN_AREAS:
        if area in text_lower:
            matched_areas.append(area.title())

    # Look for street / house / sector patterns
    sector_match = re.search(r"\b(sector\s+[0-9]{1,2}[a-z]?)\b", text, re.IGNORECASE)
    house_match = re.search(r"\b(house\s+(?:no\.?\s*)?[0-9a-z\-/]+)\b", text, re.IGNORECASE)
    plot_match = re.search(r"\b(plot\s+(?:no\.?\s*)?[0-9a-z\-/]+)\b", text, re.IGNORECASE)

    parts: list[str] = []
    if house_match:
        parts.append(house_match.group(1).title())
    if plot_match:
        parts.append(plot_match.group(1).title())
    if sector_match:
        parts.append(sector_match.group(1).title())
    parts.extend(matched_areas)

    if parts:
        # Deduplicate while preserving order
        unique_parts = list(dict.fromkeys(parts))
        return ", ".join(unique_parts)

    # If phrases like 'near ...' or 'at ...' are found
    loc_phrase = re.search(r"\b(?:near|at|in front of|opposite)\s+([^,\.\n]+)", text, re.IGNORECASE)
    if loc_phrase:
        return loc_phrase.group(0).strip()

    return None


def detect_category(text: str) -> str | None:
    """Match message against pilot categories."""
    text_lower = text.lower()
    for cat_name, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return cat_name
    return None


def analyze_citizen_intent(
    current_message: str,
    case_history: list[str] | None = None,
    existing_category: str | None = None,
    existing_ward: str | None = None,
    existing_address: str | None = None,
) -> ExtractedEntities:
    """Classify the citizen's intent and extract grievance slots across conversation history."""
    all_text = " ".join((case_history or []) + [current_message])
    curr_lower = current_message.lower()

    # Detect Hindi language
    is_hindi = any(
        "\u0900" <= char <= "\u097f" for char in current_message
    ) or any(
        w in curr_lower
        for w in ["kahan", "kaise", "kitne", "hai", "kya", "madad", "chahiye"]
    )
    lang = "hi" if is_hindi else "en"

    # 1. Geographic boundary check
    if any(ob in curr_lower for ob in OUT_OF_BOUNDARY_KEYWORDS):
        return ExtractedEntities(
            intent="unsupported",
            is_out_of_boundary=True,
            language=lang,
        )

    # 2. Extract Category
    detected_cat = detect_category(current_message)
    category_switched = bool(
        detected_cat and existing_category and detected_cat != existing_category
    )
    category = detected_cat or existing_category
    if not category and case_history:
        category = detect_category(all_text)

    # 3. Extract Wards, Pole Numbers, and Address details
    if category_switched:
        ward = extract_ward(current_message)
        pole_number = extract_pole_number(current_message)
        address = extract_address_and_area(current_message)
        cat_fields = extract_category_fields(category, current_message)
    else:
        ward = extract_ward(current_message) or existing_ward or extract_ward(all_text)
        pole_number = extract_pole_number(current_message) or extract_pole_number(all_text)
        address = extract_address_and_area(current_message) or existing_address or extract_address_and_area(all_text)
        cat_fields = extract_category_fields(category, current_message, existing_fields=extract_category_fields(category, all_text))

    if pole_number:
        cat_fields["pole_number"] = pole_number

    # Detect Hindi language
    is_hindi = any(
        "\u0900" <= char <= "\u097f" for char in current_message
    ) or any(
        w in curr_lower
        for w in ["kahan", "kaise", "kitne", "hai", "kya", "madad", "chahiye"]
    )
    lang = "hi" if is_hindi else "en"

    # 4. Distinguish between Informational inquiry vs. Grievance filing
    informational_markers = [
        "how many days",
        "how long",
        "what is",
        "how to",
        "procedure",
        "timeline",
        "rules",
        "citizen charter",
        "helpline",
        "where can i",
        "tell me about",
        "kitne din",
        "kya niyam",
        "sampark",
        "181",
        "number",
        "kitna samay",
        "kaise kare",
        "kahan kare",
        "कितने दिन",
        "कितना समय",
        "नियम",
        "समय सीमा",
        "प्रक्रिया",
        "सिटिजन चार्टर",
        "नागरिक अधिकार पत्र",
        "कैसे करें",
        "कहाँ करें",
        "हेल्पलाइन",
        "अधिनियम",
        "प्रावधान",
    ]

    actionable_markers = [
        "not working",
        "broken",
        "dark",
        "off",
        "pile",
        "piling",
        "lying",
        "damaged",
        "pothole",
        "overflow",
        "clogged",
        "choked",
        "hazard",
        "sparking",
        "since",
        "for the past",
        "front of",
        "near",
        "house",
        "sector",
        "ward",
        "खराब",
        "बंद",
        "टूटा",
        "गड्ढा",
        "पड़ा",
        "दुर्गंध",
        "जलभराव",
        "जाम",
    ]

    has_info_markers = any(m in curr_lower for m in informational_markers)
    has_location_anchors = bool(ward) or bool(address) or any(
        loc in curr_lower
        for loc in [
            "my house",
            "in front of",
            "our street",
            "our colony",
            "here at",
            "outside",
            "near",
            "मेरे घर",
            "सामने",
            "कॉलोनी",
        ]
    )

    if has_info_markers and not has_location_anchors and not existing_category:
        return ExtractedEntities(
            intent="informational",
            category=category,
            language=lang,
        )

    # If it's not a pure question and has category or actionable markers, treat as grievance filing
    if category or any(a in curr_lower for a in actionable_markers) or existing_category:
        missing_fields: list[str] = []
        if not category:
            missing_fields.append("category")
        if not address:
            missing_fields.append("location_address")
        if not ward:
            missing_fields.append("location_ward")

        for req_key in get_required_fields_for_category(category):
            if req_key not in ("description", "location_address", "location_ward") and not cat_fields.get(req_key):
                missing_fields.append(req_key)

        return ExtractedEntities(
            intent="grievance_filing",
            category=category,
            ward=ward,
            address=address,
            pole_number=pole_number,
            category_fields=cat_fields,
            language=lang,
            missing_fields=missing_fields,
        )

    # Default fallback to informational
    return ExtractedEntities(
        intent="informational",
        category=category,
        language=lang,
    )
