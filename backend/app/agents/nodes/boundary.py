"""Geographic Boundary Protection Agent Node."""

from app.agents.state import JanSarathiGraphState


def out_of_boundary_agent_node(state: JanSarathiGraphState) -> dict:
    """Politely informs the citizen when an out-of-boundary geography is detected.

    Jan Sarathi's initial pilot geography is strictly Jaipur, Rajasthan.
    Requests targeting Delhi, Mumbai, Bengaluru, etc., are gracefully handled
    without polluting the municipal database or filing invalid state complaints.
    """
    lang = state.get("language_code", "hi")

    if lang == "hi":
        reply = (
            "जन सारथी वर्तमान में केवल जयपुर, राजस्थान (हेरिटेज एवं ग्रेटर नगर निगम) के लिए संचालित है। "
            "अन्य राज्यों और शहरों (जैसे दिल्ली, मुंबई आदि) के लिए सेवा विस्तार आगामी चरणों में किया जाएगा। "
            "राज्य स्तरीय सहायता अथवा अन्य जिलों के लिए राजस्थान संपर्क हेल्पलाइन 181 पर संपर्क करें। "
            "कृपया जयपुर क्षेत्र से संबंधित शिकायत या प्रश्न साझा करें।"
        )
    else:
        reply = (
            "Jan Sarathi is currently piloting exclusively in Jaipur, Rajasthan (Heritage and Greater Municipal Corporations). "
            "Support for other cities and states (such as Delhi, Mumbai, etc.) is scheduled for future expansion. "
            "For grievances in other regions or statewide assistance, please contact Rajasthan Sampark Helpline 181. "
            "Please provide an inquiry or grievance located within Jaipur."
        )

    return {
        "reply_message": reply,
        "is_out_of_boundary": True,
        "next_step": "completed",
    }
