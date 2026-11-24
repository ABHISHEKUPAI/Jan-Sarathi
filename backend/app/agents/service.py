"""High-level service orchestrator for Jan Sarathi LangGraph agent runs."""

from datetime import datetime, timezone
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graphs.grievance_graph import grievance_graph
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintStatus


def execute_agentic_case_turn(
    db: Session,
    user: User,
    case_id: UUID,
    user_input: str,
    citizen_approved: bool = False,
    raw_media_bytes: bytes | None = None,
) -> dict:
    """Execute a single conversational or approval turn through the LangGraph StateGraph."""
    # 1. Multi-tenant case ownership validation
    case = db.get(Case, case_id)
    if case is None or case.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    # 2. Record incoming user message
    user_msg = Message(case_id=case.id, content=user_input)
    db.add(user_msg)
    db.flush()

    # 3. Check for existing complaint draft on case
    existing_complaint = db.scalar(
        select(Complaint)
        .where(Complaint.case_id == case.id)
        .order_by(Complaint.created_at.desc())
    )

    # Build input state for LangGraph
    thread_id = str(case.id)
    config = {"configurable": {"thread_id": thread_id, "db": db}}

    extracted_entities = {}
    if existing_complaint:
        if existing_complaint.location_address:
            extracted_entities["address"] = existing_complaint.location_address
        if existing_complaint.location_ward:
            extracted_entities["ward"] = existing_complaint.location_ward

    initial_state = {
        "case_id": str(case.id),
        "user_id": str(user.id),
        "raw_input": user_input,
        "language_code": user.preferred_language if hasattr(user, "preferred_language") else "hi",
        "category": existing_complaint.category if existing_complaint else None,
        "extracted_entities": extracted_entities,
        "citizen_approved": citizen_approved,
        "raw_media_bytes": raw_media_bytes,
        "messages": [{"role": "user", "content": user_input}],
    }

    old_category = existing_complaint.category if existing_complaint else None

    # 4. Invoke LangGraph StateGraph
    final_state = grievance_graph.invoke(initial_state, config=config)

    # 5. Persist assistant reply in database
    reply_text = final_state.get("reply_message", "आपकी शिकायत पर कार्यवाही की जा रही है।")
    assistant_msg = Message(case_id=case.id, content=reply_text)
    db.add(assistant_msg)

    # 6. Synchronize database Complaint model only if intent is grievance_filing or category exists
    complaint = existing_complaint
    if not complaint and (final_state.get("category") or final_state.get("intent") == "grievance_filing"):
        complaint = Complaint(
            case_id=case.id,
            user_id=user.id,
            description_original=user_input,
            status=ComplaintStatus.DRAFT,
        )
        db.add(complaint)

    cat_changed = bool(
        final_state.get("category") and old_category and final_state["category"] != old_category
    )

    if final_state.get("category"):
        complaint.category = final_state["category"]

    if complaint:
        entities = final_state.get("extracted_entities", {})
        if entities.get("address"):
            complaint.location_address = entities["address"]
        elif cat_changed:
            complaint.location_address = None

        if entities.get("ward"):
            complaint.location_ward = entities["ward"]
        elif cat_changed:
            complaint.location_ward = None

        if final_state.get("draft_description"):
            complaint.description_draft = final_state["draft_description"]
            if complaint.status == ComplaintStatus.DRAFT:
                complaint.status = ComplaintStatus.AWAITING_APPROVAL
        elif cat_changed:
            complaint.description_draft = None
            complaint.payload_checksum_sha256 = None
            complaint.status = ComplaintStatus.DRAFT
            complaint.authority_id = None
            complaint.channel_id = None

        if final_state.get("payload_checksum_sha256"):
            complaint.payload_checksum_sha256 = final_state["payload_checksum_sha256"]

        if final_state.get("citizen_approved") and not complaint.approved_at:
            complaint.approved_at = datetime.now(timezone.utc)
            if complaint.status in (ComplaintStatus.DRAFT, ComplaintStatus.AWAITING_APPROVAL):
                complaint.status = ComplaintStatus.APPROVED

        if final_state.get("expected_days"):
            complaint.expected_resolution_days = final_state["expected_days"]

        if final_state.get("assigned_officer_tier"):
            complaint.assigned_officer_tier = final_state["assigned_officer_tier"]

        if final_state.get("external_grievance_id"):
            complaint.external_grievance_id = final_state["external_grievance_id"]
            complaint.status = ComplaintStatus.SUBMITTED
            complaint.submitted_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "reply_message": reply_text,
        "intent": final_state.get("intent"),
        "category": final_state.get("category"),
        "missing_fields": final_state.get("missing_fields", []),
        "requires_approval": (
            bool(final_state.get("draft_description"))
            and not final_state.get("citizen_approved", False)
            and not final_state.get("external_grievance_id")
        ),
        "draft_description": final_state.get("draft_description"),
        "approval_hash": final_state.get("payload_checksum_sha256"),
        "external_grievance_id": final_state.get("external_grievance_id"),
        "assigned_officer_tier": final_state.get("assigned_officer_tier"),
        "expected_days": final_state.get("expected_days"),
        "first_appellate_authority": final_state.get("first_appellate_authority"),
        "control_room_helpline": final_state.get("control_room_helpline"),
        "citations": final_state.get("citations", []),
        "knowledge_answer": final_state.get("knowledge_answer"),
        "is_ambiguous": final_state.get("is_ambiguous", False),
        "ambiguity_options": final_state.get("ambiguity_options", []),
        "is_out_of_boundary": final_state.get("is_out_of_boundary", False),
        "has_evidence": final_state.get("has_evidence", False),
        "evidence_status": final_state.get("evidence_status"),
        "evidence_quality": final_state.get("evidence_quality"),
        "defect_verified": final_state.get("defect_verified", False),
        "defect_confidence": final_state.get("defect_confidence"),
    }
