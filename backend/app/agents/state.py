"""State definition for Jan Sarathi LangGraph agentic workflows."""

from typing import Annotated, Any
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class JanSarathiGraphState(TypedDict, total=False):
    """Central shared-state dictionary for the multi-agent execution pipeline.

    Every agent node in LangGraph reads from this state and returns partial
    updates to mutate specific fields deterministically.
    """

    # Identifiers & Context
    case_id: str
    user_id: str
    language_code: str  # e.g. "hi", "en"
    raw_input: str

    # Conversational messages
    messages: Annotated[list[dict[str, Any]], add_messages]

    # Intent Classification & Categorization
    intent: str | None  # "grievance_filing" | "service_inquiry" | "proposal" | "unsupported"
    category: str | None  # "street_lighting", "sanitation_garbage", "road_defects", etc.
    extracted_entities: dict[str, Any]  # ward, address, pole_number, landmark, etc.
    required_fields: list[str]
    missing_fields: list[str]
    is_out_of_boundary: bool
    is_ambiguous: bool
    ambiguity_options: list[str]
    active_corridor: str | None

    # Evidence Quality & Computer Vision
    raw_media_bytes: bytes | None
    has_evidence: bool
    offer_proof: bool
    proof_prompted: bool
    proof_declined: bool
    evidence_status: str | None  # "valid" | "blurry" | "too_dark" | "rejected" | "defect_unverified"
    evidence_quality: dict[str, Any] | None
    defect_verified: bool
    defect_confidence: float | None
    defect_details: dict[str, Any] | None

    # Government Authority & Jurisdiction
    jurisdiction_resolved: bool
    authority_id: str | None
    authority_name: str | None
    channel_id: str | None
    channel_name: str | None
    expected_days: int | None
    assigned_officer_tier: str | None
    first_appellate_authority: str | None
    second_appellate_authority: str | None
    control_room_helpline: str | None
    statutory_act_clause: str | None

    # Complaint Formulation & Cryptographic Consent
    draft_subject: str | None
    draft_description: str | None
    structured_fields: list[dict[str, str]]
    payload_checksum_sha256: str | None
    citizen_approved: bool

    # Submission & Official Gateway Dispatch
    external_grievance_id: str | None
    dispatch_receipt: dict[str, Any] | None

    # Conversational UI Output
    reply_message: str
    next_step: str
    interrupt_reason: str | None

    # RAG Knowledge Engine & Citations
    knowledge_answer: str | None
    citations: list[dict[str, Any]]
