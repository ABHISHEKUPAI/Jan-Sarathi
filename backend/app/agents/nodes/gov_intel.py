"""Government Intelligence & Jurisdiction Resolution Agent Node."""

import re
from app.agents.state import JanSarathiGraphState
from app.modules.dispatch.adapters import DEFAULT_HIERARCHY, OFFICER_HIERARCHIES, get_officer_tier
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES


def gov_intelligence_node(state: JanSarathiGraphState) -> dict:
    """Deterministically resolves government authority, statutory SLA, and grievance channel.

    Reads:
        - category: Grievance category key.
        - extracted_entities: Address, ward, area.

    Writes:
        - jurisdiction_resolved: True if resolved.
        - authority_name: Responsible department/body.
        - channel_name: Official portal name.
        - expected_days: Statutory resolution commitment under Public Service Delivery Act 2011.
        - assigned_officer_tier: Designation of the designated public grievance officer.
    """
    category = state.get("category", "street_lighting")
    entities = state.get("extracted_entities", {})
    ward = entities.get("ward")
    address = (entities.get("address") or "").lower()

    # Determine authority based on verified Jaipur municipal ward distribution:
    # JMC Heritage: Wards 1 to 100 (Amer, Hawa Mahal, Kishanpole, Adarsh Nagar zones)
    # JMC Greater: Wards 101 to 250 (Mansarovar, Malviya Nagar, Sanganer, Civil Lines, Jhotwara zones)
    ward_num = None
    if ward:
        digits = re.findall(r"\d+", str(ward))
        if digits:
            ward_num = int(digits[0])

    if ward_num is not None:
        is_heritage = ward_num <= 100
    else:
        is_heritage = any(
            area in address
            for area in [
                "heritage",
                "amer",
                "hawa mahal",
                "kishanpole",
                "adarsh nagar",
                "walled city",
                "johri bazaar",
                "ajmeri gate",
            ]
        )

    if category == "water_supply":
        authority_name = "Public Health Engineering Department (PHED / Jaipur Jal Board)"
    else:
        authority_name = (
            "Jaipur Municipal Corporation (Heritage)"
            if is_heritage
            else "Jaipur Municipal Corporation (Greater)"
        )
    channel_name = "Jaipur Samadhan Portal (samadhan.jaipurmc.org)"

    # Resolve expected SLA working days
    expected_days = 7
    if category in PILOT_CATEGORIES:
        expected_days = PILOT_CATEGORIES[category].expected_days

    # Resolve officer hierarchy
    officer_tier = get_officer_tier(category=category, escalation_level=0)
    first_appellate = get_officer_tier(category=category, escalation_level=1)
    second_appellate = get_officer_tier(category=category, escalation_level=2)

    helplines = {
        "street_lighting": "0141-2747400 / Dial 181",
        "sanitation_garbage": "0141-2741424 / Dial 181",
        "road_defects": "0141-2742823 / Dial 181",
        "drainage_waterlogging": "0141-2742823 / Dial 181",
        "water_supply": "0141-2222585 / Dial 181",
    }
    control_room = helplines.get(category or "", "Dial 181 (Rajasthan Sampark)")

    return {
        "jurisdiction_resolved": True,
        "authority_name": authority_name,
        "channel_name": channel_name,
        "expected_days": expected_days,
        "assigned_officer_tier": officer_tier,
        "first_appellate_authority": first_appellate,
        "second_appellate_authority": second_appellate,
        "control_room_helpline": control_room,
        "statutory_act_clause": "Section 4, Rajasthan Guaranteed Delivery of Public Services Act 2011 (राजस्थान लोक सेवा गारंटी अधिनियम 2011)",
        "next_step": "formulation_agent",
    }
