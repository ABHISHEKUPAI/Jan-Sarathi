"""Human-In-The-Loop Citizen Approval Gate Node."""

from app.agents.state import JanSarathiGraphState


def approval_gate_node(state: JanSarathiGraphState) -> dict:
    """Enforces explicit human approval before any external government submission.

    Reads:
        - citizen_approved: Boolean flag from authenticated user consent.
        - payload_checksum_sha256: Hash of approved draft.

    Writes:
        - interrupt_reason: Set if unapproved.
        - next_step: 'submission_agent' if approved, else 'halt_for_human'.
    """
    is_approved = state.get("citizen_approved", False)

    if not is_approved:
        return {
            "interrupt_reason": "awaiting_citizen_approval",
            "next_step": "halt_for_human",
        }

    return {
        "interrupt_reason": None,
        "next_step": "submission_agent",
    }
