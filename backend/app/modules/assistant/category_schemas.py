"""Schema-driven dynamic slot definitions, extraction rules, and petition formatters per civic category."""

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FieldDefinition:
    """Definition of a single category-specific slot."""

    key: str
    label_en: str
    label_hi: str
    field_type: str = "text"  # "text" | "enum" | "number" | "boolean"
    required: bool = False
    prompt_en: str = ""
    prompt_hi: str = ""
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class CategoryFormSchema:
    """Dynamic intake and legal formatting schema for a grievance category."""

    category_key: str
    department_wing_en: str
    department_wing_hi: str
    fields: tuple[FieldDefinition, ...] = field(default_factory=tuple)


COMMON_PROMPTS_EN: dict[str, str] = {
    "location_address": "Please provide the nearby landmark or street address (e.g., 'Opposite GT Central, Malviya Nagar').",
    "location_ward": "Please specify your Municipal Ward number or colony name to route this to the correct corporation.",
    "description": "Please provide more details regarding the issue (duration, severity).",
}

COMMON_PROMPTS_HI: dict[str, str] = {
    "location_address": "कृपया समस्या का नजदीकी पता या लैंडमार्क बताएं (जैसे: 'गौरव टावर के सामने, मालवीय नगर')।",
    "location_ward": "कृपया अपना वार्ड नंबर या कॉलोनी का नाम बताएं ताकि हम संबंधित नगर निगम को सूचित कर सकें।",
    "description": "कृपया समस्या का थोड़ा और विवरण दें (कब से है, कितनी गंभीर है)।",
}


CATEGORY_SCHEMAS: dict[str, CategoryFormSchema] = {
    "street_lighting": CategoryFormSchema(
        category_key="street_lighting",
        department_wing_en="Public Lighting & Electrical Wing",
        department_wing_hi="सार्वजनिक प्रकाश एवं विद्युत अनुभाग",
        fields=(
            FieldDefinition(
                key="pole_number",
                label_en="Pole / Asset ID",
                label_hi="खंभा नंबर / पोल आईडी",
                field_type="text",
                required=False,
                prompt_en="If visible, please share the streetlight pole number.",
                prompt_hi="यदि संभव हो तो स्ट्रीट लाइट के खंभे का नंबर बताएं।",
            ),
            FieldDefinition(
                key="fault_type",
                label_en="Electrical Fault Type",
                label_hi="विद्युत खराबी का प्रकार",
                field_type="enum",
                required=False,
                options=(
                    "Sparking / Live Wire Hazard",
                    "Entire Street / Stretch Dark",
                    "Flickering / Loose Connection",
                    "Single Light Non-Functional",
                ),
            ),
            FieldDefinition(
                key="outage_duration",
                label_en="Outage Duration",
                label_hi="खराबी की अवधि",
                field_type="text",
                required=False,
            ),
        ),
    ),
    "sanitation_garbage": CategoryFormSchema(
        category_key="sanitation_garbage",
        department_wing_en="Health & Sanitation Wing",
        department_wing_hi="स्वास्थ्य एवं स्वच्छता अनुभाग",
        fields=(
            FieldDefinition(
                key="waste_type",
                label_en="Waste / Sanitation Classification",
                label_hi="कचरा / स्वच्छता श्रेणी",
                field_type="enum",
                required=False,
                options=(
                    "Dead Animal Removal (Urgent)",
                    "Overflowing Public Dustbin / Hopper",
                    "Uncollected Door-to-Door / Road Pile-up",
                    "Open Sweeping / General Litter",
                ),
            ),
            FieldDefinition(
                key="collection_missed_days",
                label_en="Duration / Days Missed",
                label_hi="कचरा न उठने की अवधि",
                field_type="text",
                required=False,
            ),
        ),
    ),
    "road_defects": CategoryFormSchema(
        category_key="road_defects",
        department_wing_en="Public Works & Civil Engineering Wing",
        department_wing_hi="लोक निर्माण एवं सड़क अभियांत्रिकी अनुभाग",
        fields=(
            FieldDefinition(
                key="defect_type",
                label_en="Road Defect Type",
                label_hi="सड़क क्षति का प्रकार",
                field_type="enum",
                required=False,
                options=(
                    "Road Cave-in / Collapsed Stretch",
                    "Open Trench / Unfilled Road Cut",
                    "Deep Pothole / Damaged Asphalt",
                ),
            ),
            FieldDefinition(
                key="traffic_hazard",
                label_en="Traffic & Pedestrian Risk",
                label_hi="यातायात एवं सुरक्षा जोखिम",
                field_type="text",
                required=False,
            ),
        ),
    ),
    "drainage_waterlogging": CategoryFormSchema(
        category_key="drainage_waterlogging",
        department_wing_en="Sewerage & Drainage Wing",
        department_wing_hi="सीवरेज एवं जल निकासी अनुभाग",
        fields=(
            FieldDefinition(
                key="drain_issue_type",
                label_en="Drainage Issue Type",
                label_hi="जल निकासी समस्या प्रकार",
                field_type="enum",
                required=False,
                options=(
                    "Open / Missing Manhole Cover",
                    "Sewage Overflow on Road",
                    "Choked Drain / Standing Waterlogging",
                ),
            ),
            FieldDefinition(
                key="manhole_open",
                label_en="Open Manhole Hazard",
                label_hi="खुला मैनहोल खतरा",
                field_type="boolean",
                required=False,
            ),
        ),
    ),
    "water_supply": CategoryFormSchema(
        category_key="water_supply",
        department_wing_en="Public Health Engineering Dept (PHED / Jal Board)",
        department_wing_hi="जन स्वास्थ्य अभियांत्रिकी विभाग (जलदाय विभाग)",
        fields=(
            FieldDefinition(
                key="supply_issue_type",
                label_en="Water Supply Issue Type",
                label_hi="पेयजल समस्या का प्रकार",
                field_type="enum",
                required=True,
                prompt_en=(
                    "Please specify the exact water supply issue: "
                    "(1) No water / Low pressure, (2) Dirty or contaminated water, or (3) Main pipeline leakage."
                ),
                prompt_hi=(
                    "कृपया पेयजल समस्या का सही प्रकार बताएं: "
                    "(1) पानी न आना / कम प्रेशर, (2) गंदा या बदबूदार पानी, या (3) मुख्य पाइपलाइन लीकेज।"
                ),
                options=(
                    "No Water Supply / Low Pressure",
                    "Contaminated / Dirty Water",
                    "Pipeline Burst / Water Leakage",
                ),
            ),
            FieldDefinition(
                key="consumer_number",
                label_en="Water Consumer / Account No.",
                label_hi="जल उपभोक्ता संख्या",
                field_type="text",
                required=False,
                prompt_en="If applicable, please share your PHED consumer number (optional).",
                prompt_hi="यदि उपलब्ध हो तो अपना जलदाय उपभोक्ता नंबर बताएं (वैकल्पिक)।",
            ),
        ),
    ),
}


def _extract_duration_phrase(text: str) -> str | None:
    match_en = re.search(
        r"\b(?:for|past|since|last)?\s*(\d+\s+(?:day|days|week|weeks|hour|hours))\b",
        text,
        re.IGNORECASE,
    )
    if match_en:
        return match_en.group(1)
    match_hi = re.search(r"(\d+\s*(?:दिन|हफ्ते|सप्ताह|घंटे))", text)
    if match_hi:
        return match_hi.group(1)
    return None


def extract_category_fields(
    category: str | None,
    text: str,
    existing_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract category-specific slots from citizen text while preserving accumulated slots."""
    slots: dict[str, Any] = dict(existing_fields or {})
    if not category or not text:
        return slots

    t = text.lower()
    duration = _extract_duration_phrase(text)

    if category == "street_lighting":
        if any(k in t for k in ("spark", "live wire", "short circuit", "shock", "करंट", "चिंगारी")):
            slots["fault_type"] = "Sparking / Live Wire Hazard"
        elif any(k in t for k in ("entire street", "all lights", "whole road", "पूरी गली", "सारी लाइट")):
            slots["fault_type"] = "Entire Street / Stretch Dark"
        elif any(k in t for k in ("flicker", "blink", "loose", "टिमटिमा")):
            slots["fault_type"] = "Flickering / Loose Connection"
        elif not slots.get("fault_type") and any(
            k in t for k in ("dark", "broken", "off", "not working", "खराब", "बंद", "अंधेरा")
        ):
            slots["fault_type"] = "Single Light Non-Functional"
        if duration:
            slots["outage_duration"] = duration

    elif category == "sanitation_garbage":
        if any(k in t for k in ("dead animal", "carcass", "मृत पशु", "मरा हुआ")):
            slots["waste_type"] = "Dead Animal Removal (Urgent)"
        elif any(k in t for k in ("dustbin", "bin", "container", "डस्टबिन", "कूड़ेदान")):
            slots["waste_type"] = "Overflowing Public Dustbin / Hopper"
        elif not slots.get("waste_type") and any(
            k in t for k in ("garbage", "pile", "trash", "waste", "dump", "कचरा", "कूड़ा", "गंदगी")
        ):
            slots["waste_type"] = "Uncollected Door-to-Door / Road Pile-up"
        if duration:
            slots["collection_missed_days"] = duration

    elif category == "road_defects":
        if any(k in t for k in ("cave", "collapse", "sinkhole", "धंस")):
            slots["defect_type"] = "Road Cave-in / Collapsed Stretch"
        elif any(k in t for k in ("cut", "trench", "dug", "खुदाई")):
            slots["defect_type"] = "Open Trench / Unfilled Road Cut"
        elif not slots.get("defect_type") and any(
            k in t for k in ("pothole", "damaged", "broken", "gaddha", "गड्ढा", "गड्ढे", "टूटी")
        ):
            slots["defect_type"] = "Deep Pothole / Damaged Asphalt"

        if any(
            k in t
            for k in (
                "accident",
                "blocking",
                "school",
                "hospital",
                "main road",
                "danger",
                "मुख्य सड़क",
                "दुर्घटना",
                "खतरनाक",
            )
        ):
            slots["traffic_hazard"] = "High Risk (Main Road / Safety Hazard)"
        elif not slots.get("traffic_hazard") and slots.get("defect_type"):
            slots["traffic_hazard"] = "Moderate Local Disruption"

    elif category == "drainage_waterlogging":
        if any(k in t for k in ("manhole", "मैनहोल")):
            slots["drain_issue_type"] = "Open / Missing Manhole Cover"
            slots["manhole_open"] = "Yes - Urgent Safety Hazard"
        elif any(k in t for k in ("sewage", "gutter", "सीवर", "गंदा पानी")):
            slots["drain_issue_type"] = "Sewage Overflow on Road"
        elif not slots.get("drain_issue_type") and any(
            k in t for k in ("drain", "waterlog", "choked", "clogged", "नाली", "जलभराव", "नाला")
        ):
            slots["drain_issue_type"] = "Choked Drain / Standing Waterlogging"

    elif category == "water_supply":
        if any(
            k in t
            for k in (
                "no water",
                "low pressure",
                "dry tap",
                "not coming",
                "पानी नहीं",
                "कम प्रेशर",
                "नल नहीं",
                "बंद है",
            )
        ) or t.strip() in ("1", "option 1"):
            slots["supply_issue_type"] = "No Water Supply / Low Pressure"
        elif any(
            k in t
            for k in (
                "dirty",
                "contaminated",
                "smell",
                "sewer mixed",
                "muddy",
                "गंदा",
                "दूषित",
                "बदबू",
            )
        ) or t.strip() in ("2", "option 2"):
            slots["supply_issue_type"] = "Contaminated / Dirty Water"
        elif any(
            k in t
            for k in (
                "leak",
                "burst",
                "broken pipe",
                "flowing",
                "wastage",
                "लीक",
                "लीकेज",
                "फूटी",
                "पाइप फट",
            )
        ) or t.strip() in ("3", "option 3"):
            slots["supply_issue_type"] = "Pipeline Burst / Water Leakage"

        consumer_match = re.search(
            r"(?:consumer|account|connection|कनेक्शन|उपभोक्ता)\s*(?:no\.?|id|number|संख्या)?\s*[:#]?\s*([A-Za-z0-9\-/]{4,20})",
            text,
            re.IGNORECASE,
        )
        if consumer_match:
            slots["consumer_number"] = consumer_match.group(1)

    return slots


def get_required_fields_for_category(category: str | None) -> list[str]:
    """Return ordered mandatory fields combining core routing slots + category-specific required slots."""
    base = ["description", "location_address", "location_ward"]
    schema = CATEGORY_SCHEMAS.get(category or "")
    if schema:
        for f in schema.fields:
            if f.required and f.key not in base:
                base.append(f.key)
    return base


def get_field_prompt(category: str | None, field_key: str, lang: str = "en") -> str:
    """Resolve the natural bilingual prompt for a missing field from category schema or common prompts."""
    schema = CATEGORY_SCHEMAS.get(category or "")
    if schema:
        for f in schema.fields:
            if f.key == field_key:
                prompt = f.prompt_hi if lang == "hi" else f.prompt_en
                if prompt:
                    return prompt

    if lang == "hi":
        return COMMON_PROMPTS_HI.get(
            field_key,
            "कृपया आगे की प्रक्रिया के लिए आवश्यक जानकारी साझा करें।",
        )
    return COMMON_PROMPTS_EN.get(
        field_key,
        "Please provide the required details to proceed.",
    )


def build_structured_display_fields(
    category: str | None,
    entities: dict[str, Any] | None,
    lang: str = "en",
) -> list[dict[str, str]]:
    """Build ordered list of label-value pairs for displaying category-specific payload in UI."""
    slots = entities or {}
    schema = CATEGORY_SCHEMAS.get(category or "")
    items: list[dict[str, str]] = []

    if schema:
        for f in schema.fields:
            val = slots.get(f.key)
            if val is not None and str(val).strip():
                items.append(
                    {
                        "key": f.key,
                        "label": f.label_hi if lang == "hi" else f.label_en,
                        "value": str(val),
                    }
                )
    else:
        for k, v in slots.items():
            if k not in ("address", "ward") and v is not None and str(v).strip():
                items.append(
                    {
                        "key": k,
                        "label": k.replace("_", " ").title(),
                        "value": str(v),
                    }
                )
    return items


def format_category_specific_details(
    category: str | None,
    entities: dict[str, Any] | None,
    lang: str = "en",
) -> str:
    """Format category-specific structured details block for insertion into the formal petition."""
    fields = build_structured_display_fields(category, entities, lang=lang)
    if not fields:
        return ""
    header = "श्रेणी-विशिष्ट विवरण" if lang == "hi" else "Category-Specific Details"
    lines = [f"{item['label']}: {item['value']}" for item in fields]
    return f"{header}: " + "; ".join(lines) + "."
