"""Dynamic Questioning & Conversation Agent Node."""

from app.agents.state import JanSarathiGraphState
from app.modules.assistant.category_schemas import get_field_prompt
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES

PROMPTS_HI = {
    "location_address": "कृपया समस्या का नजदीकी पता या लैंडमार्क बताएं (जैसे: 'गौरव टावर के सामने, मालवीय नगर')।",
    "location_ward": "कृपया अपना वार्ड नंबर या कॉलोनी का नाम बताएं ताकि हम संबंधित नगर निगम को सूचित कर सकें।",
    "description": "कृपया समस्या का थोड़ा और विवरण दें (कब से है, कितनी गंभीर है)।",
    "pole_number": "यदि संभव हो तो स्ट्रीट लाइट के खंभे का नंबर बताएं।",
}

PROMPTS_EN = {
    "location_address": "Please provide the nearby landmark or street address (e.g., 'Opposite GT Central, Malviya Nagar').",
    "location_ward": "Please specify your Municipal Ward number or colony name to route this to the correct corporation.",
    "description": "Please provide more details regarding the issue (duration, severity).",
    "pole_number": "If visible, please share the streetlight pole number.",
}


def conversation_agent_node(state: JanSarathiGraphState) -> dict:
    """Generates dynamic follow-up questions to collect missing mandatory fields.

    Reads:
        - missing_fields: List of missing field keys.
        - language_code: 'hi' or 'en'.
        - category: Grievance category.

    Writes:
        - reply_message: Natural language prompt for the citizen.
        - next_step: 'wait_for_user_input'.
    """
    missing = state.get("missing_fields", [])
    lang = state.get("language_code", "hi")
    category = state.get("category")

    prompts = PROMPTS_HI if lang == "hi" else PROMPTS_EN

    if not missing:
        if (
            state.get("offer_proof")
            and not state.get("has_evidence")
            and not state.get("proof_declined")
        ):
            proof_prompt = (
                "हमें आपकी शिकायत के सभी आवश्यक विवरण मिल गए हैं। शिकायत का प्रारूप तैयार करने से पहले, क्या आप समस्या की कोई **फ़ोटो (प्रमाण)** अपलोड करना चाहेंगे? "
                "प्रमाण अपलोड करने से आपकी शिकायत की **प्राथमिकता (Priority) बढ़ जाती है**। "
                "यदि आपके पास फ़ोटो नहीं है, तो कृपया **'नहीं'** लिखें या आगे बढ़ें और हम तुरंत शिकायत तैयार कर देंगे।"
                if lang == "hi"
                else "We have all the required details. Before drafting your complaint, would you like to upload a **photo as proof** of the issue? "
                "Attaching proof **increases your complaint's priority** for faster action. "
                "If not, reply **'No'** (or click **No, Proceed to Draft**) to continue drafting."
            )
            return {
                "proof_prompted": True,
                "reply_message": proof_prompt,
                "next_step": "wait_for_proof",
            }

        category_name = category
        if category and category in PILOT_CATEGORIES:
            info = PILOT_CATEGORIES[category]
            category_name = info.name_hi if lang == "hi" else info.name_en

        msg = (
            f"धन्यवाद! हमें आपकी {category_name} संबंधी शिकायत के सभी आवश्यक विवरण मिल गए हैं। "
            "हम आधिकारिक शिकायत पत्र तैयार कर रहे हैं।"
            if lang == "hi"
            else f"Thank you! We have collected all required information for your {category_name} grievance. "
            "We are now formulating the formal complaint."
        )
        return {
            "reply_message": msg,
            "next_step": "gov_intelligence_agent",
        }

    # Check if geographic ambiguity needs citizen clarification
    if state.get("is_ambiguous") and state.get("ambiguity_options"):
        options = state["ambiguity_options"]
        if lang == "hi":
            options_text = "\n".join(f"{i+1}. {opt}" for i, opt in enumerate(options))
            question = (
                f"यह स्थान दो नगर निगमों या वार्डों की सीमा पर स्थित प्रतीत होता है। "
                f"कृपया सही क्षेत्र का चयन करें:\n\n{options_text}\n\n"
                "आप विकल्प संख्या (1 या 2) लिखकर या नजदीकी लैंडमार्क बता सकते हैं।"
            )
        else:
            options_text = "\n".join(f"{i+1}. {opt}" for i, opt in enumerate(options))
            question = (
                f"This location appears to cross municipal boundaries. "
                f"Please select the correct jurisdiction:\n\n{options_text}\n\n"
                "You can reply with option 1 or 2, or specify a landmark."
            )
        return {
            "reply_message": question,
            "next_step": "wait_for_user_input",
        }

    # Ask for missing fields (if both address and ward are missing, prompt for both together)
    if "location_ward" in missing and "location_address" in missing:
        question = (
            "कृपया समस्या का नजदीकी पता, सड़क या कॉलोनी का नाम तथा वार्ड नंबर (जैसे: 'वार्ड 24, मानसरोवर') बताएं।"
            if lang == "hi"
            else "Please provide your street address or colony name and Municipal Ward number (e.g., 'Ward 24, Mansarovar')."
        )
    else:
        first_missing = missing[0]
        question = get_field_prompt(category=category, field_key=first_missing, lang=lang)

    return {
        "reply_message": question,
        "next_step": "wait_for_user_input",
    }
