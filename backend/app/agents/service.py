"""High-level service orchestrator for Jan Sarathi LangGraph agent runs."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graphs.grievance_graph import grievance_graph
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintEvent, ComplaintStatus
from app.modules.jurisdiction.service import attach_routing_and_official


def sync_complaint_from_agent_state(
    db: Session,
    case: Case,
    user: User,
    user_input: str,
    state_dict: dict[str, Any],
    existing_complaint: Complaint | None = None,
) -> Complaint | None:
    """Persist LangGraph grievance state onto Complaint and emit audit events."""
    old_category = existing_complaint.category if existing_complaint else None
    complaint = existing_complaint
    if not complaint and (
        state_dict.get("category") or state_dict.get("intent") == "grievance_filing"
    ):
        complaint = Complaint(
            case_id=case.id,
            user_id=user.id,
            description_original=user_input,
            status=ComplaintStatus.DRAFT,
        )
        db.add(complaint)

    if not complaint:
        return None

    cat_changed = bool(
        state_dict.get("category") and old_category and state_dict["category"] != old_category
    )
    if state_dict.get("category"):
        complaint.category = state_dict["category"]

    entities = state_dict.get("extracted_entities", {})
    if entities.get("address"):
        complaint.location_address = entities["address"]
    elif cat_changed:
        complaint.location_address = None

    if entities.get("ward"):
        complaint.location_ward = entities["ward"]
    elif cat_changed:
        complaint.location_ward = None

    domain_slots = {
        k: v
        for k, v in entities.items()
        if k not in ("address", "ward", "gps_lat", "gps_lon") and v is not None
    }
    if domain_slots:
        complaint.structured_payload = domain_slots
    elif cat_changed:
        complaint.structured_payload = None

    if state_dict.get("has_evidence"):
        complaint.has_evidence = True
        complaint.evidence_verified = bool(state_dict.get("defect_verified", False))
        if state_dict.get("defect_confidence") is not None:
            complaint.evidence_confidence = float(state_dict["defect_confidence"])

    if entities.get("gps_lat") is not None and entities.get("gps_lon") is not None:
        complaint.gps_latitude = float(entities["gps_lat"])
        complaint.gps_longitude = float(entities["gps_lon"])

    if state_dict.get("draft_description"):
        complaint.description_draft = state_dict["draft_description"]
        if complaint.status == ComplaintStatus.DRAFT:
            complaint.status = ComplaintStatus.AWAITING_APPROVAL
    elif cat_changed:
        complaint.description_draft = None
        complaint.payload_checksum_sha256 = None
        complaint.status = ComplaintStatus.DRAFT
        complaint.authority_id = None
        complaint.channel_id = None
        complaint.jurisdiction_id = None
        complaint.assigned_official_id = None

    if state_dict.get("payload_checksum_sha256"):
        complaint.payload_checksum_sha256 = state_dict["payload_checksum_sha256"]

    if state_dict.get("citizen_approved") and not complaint.approved_at:
        complaint.approved_at = datetime.now(UTC)
        if complaint.status in (ComplaintStatus.DRAFT, ComplaintStatus.AWAITING_APPROVAL):
            complaint.status = ComplaintStatus.APPROVED

    if state_dict.get("expected_days"):
        complaint.expected_resolution_days = state_dict["expected_days"]

    if state_dict.get("assigned_officer_tier"):
        complaint.assigned_officer_tier = state_dict["assigned_officer_tier"]

    if cat_changed:
        complaint.assigned_official_id = None

    if complaint.category or complaint.location_ward or complaint.location_address:
        attach_routing_and_official(db, complaint)

    if state_dict.get("external_grievance_id") and complaint.status != ComplaintStatus.SUBMITTED:
        now = datetime.now(UTC)
        prev_status = complaint.status.value
        expected_days = complaint.expected_resolution_days or state_dict.get("expected_days") or 7
        complaint.expected_resolution_days = expected_days
        complaint.external_grievance_id = state_dict["external_grievance_id"]
        complaint.status = ComplaintStatus.SUBMITTED
        complaint.submitted_at = now
        if not complaint.share_token:
            complaint.share_token = secrets.token_urlsafe(12)
        complaint.expected_completion_date = now.replace(microsecond=0) + timedelta(
            days=expected_days
        )
        if complaint.assigned_official_id and not complaint.assigned_at:
            complaint.assigned_at = now

        db.flush()
        db.add(
            ComplaintEvent(
                complaint_id=complaint.id,
                actor_user_id=user.id,
                actor_role=user.role.value,
                event_type="submitted",
                title="Officially Submitted",
                description=f"Transmitted to portal under ID {complaint.external_grievance_id}.",
                from_status=prev_status,
                to_status=ComplaintStatus.SUBMITTED.value,
                officer_tier=complaint.assigned_officer_tier,
                created_at=now,
            )
        )

    return complaint


def execute_agentic_case_turn(
    db: Session,
    user: User,
    case_id: UUID,
    user_input: str,
    citizen_approved: bool = False,
    raw_media_bytes: bytes | None = None,
    offer_proof: bool = False,
    language_code: str | None = None,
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
        if existing_complaint.structured_payload:
            extracted_entities.update(existing_complaint.structured_payload)
        if existing_complaint.location_address:
            extracted_entities["address"] = existing_complaint.location_address
        if existing_complaint.location_ward:
            extracted_entities["ward"] = existing_complaint.location_ward

    resolved_lang = (
        language_code
        or (user.preferred_language if hasattr(user, "preferred_language") else None)
        or "hi"
    )
    if resolved_lang.lower().startswith("hi"):
        resolved_lang = "hi"
    elif resolved_lang.lower().startswith("en"):
        resolved_lang = "en"

    # If the complaint on this case is already submitted/resolved, conclude immediately
    if (
        existing_complaint
        and existing_complaint.external_grievance_id
        and existing_complaint.status in (ComplaintStatus.SUBMITTED, ComplaintStatus.RESOLVED)
    ):
        concluded_reply = (
            f"यह शिकायत पहले ही आधिकारिक रूप से दर्ज की जा चुकी है (पंजीकरण संख्या: {existing_complaint.external_grievance_id})। "
            "कृपया ऊपर 'स्थिति देखें' (Track Status) से प्रगति जांचें या नई शिकायत के लिए नया केस शुरू करें।"
            if resolved_lang == "hi"
            else f"This grievance has already been officially registered (Registration ID: {existing_complaint.external_grievance_id}). "
            "Please use 'Track Status' above to monitor progress, or start a new case for a different issue."
        )
        db.add(Message(case_id=case.id, content=concluded_reply))
        db.commit()
        return {
            "reply_message": concluded_reply,
            "next_step": "concluded",
            "intent": "concluded",
            "category": existing_complaint.category,
            "missing_fields": [],
            "requires_approval": False,
            "draft_description": existing_complaint.description_draft,
            "structured_fields": [],
            "approval_hash": existing_complaint.payload_checksum_sha256,
            "external_grievance_id": existing_complaint.external_grievance_id,
            "assigned_officer_tier": existing_complaint.assigned_officer_tier,
            "expected_days": existing_complaint.expected_resolution_days,
            "citations": [],
            "has_evidence": bool(existing_complaint.has_evidence),
        }

    initial_state = {
        "case_id": str(case.id),
        "user_id": str(user.id),
        "raw_input": user_input,
        "language_code": resolved_lang,
        "category": existing_complaint.category if existing_complaint else None,
        "extracted_entities": extracted_entities,
        "citizen_approved": citizen_approved,
        "raw_media_bytes": raw_media_bytes,
        "evidence_status": None,
        "offer_proof": offer_proof,
        "has_evidence": bool(existing_complaint and existing_complaint.has_evidence),
        "messages": [{"role": "user", "content": user_input}],
    }

    # 4. Invoke LangGraph StateGraph
    final_state = grievance_graph.invoke(initial_state, config=config)

    # 5. Persist assistant reply in database
    reply_text = final_state.get("reply_message", "आपकी शिकायत पर कार्यवाही की जा रही है।")
    assistant_msg = Message(case_id=case.id, content=reply_text)
    db.add(assistant_msg)

    # 6. Synchronize database Complaint model
    sync_complaint_from_agent_state(
        db=db,
        case=case,
        user=user,
        user_input=user_input,
        state_dict=final_state,
        existing_complaint=existing_complaint,
    )

    db.commit()

    return {
        "reply_message": reply_text,
        "next_step": final_state.get("next_step"),
        "intent": final_state.get("intent"),
        "category": final_state.get("category"),
        "missing_fields": final_state.get("missing_fields", []),
        "requires_approval": (
            bool(final_state.get("draft_description"))
            and not final_state.get("citizen_approved", False)
            and not final_state.get("external_grievance_id")
        ),
        "draft_description": final_state.get("draft_description"),
        "structured_fields": final_state.get("structured_fields", []),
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
