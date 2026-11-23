"""Streaming execution service for LangGraph turns over WebSockets."""

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graphs.grievance_graph import grievance_graph
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.streaming.manager import ws_manager
from app.modules.streaming.schemas import StreamEventType


async def execute_agentic_case_turn_stream(
    db: Session,
    user: User,
    case_id: UUID,
    user_input: str,
    citizen_approved: bool = False,
    raw_media_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Execute LangGraph turn, broadcasting real-time progress events over WebSocket."""
    case_str = str(case_id)

    # 1. Multi-tenant case ownership validation
    case = db.get(Case, case_id)
    if case is None or case.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    # Broadcast turn started
    await ws_manager.broadcast_to_case(
        case_str,
        StreamEventType.TURN_STARTED,
        {"case_id": case_str, "user_input": user_input},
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

    config = {"configurable": {"thread_id": str(case.id), "db": db}}

    # 4. Stream LangGraph nodes in real-time
    accumulated_state: dict[str, Any] = dict(initial_state)

    for chunk in grievance_graph.stream(initial_state, config=config, stream_mode="updates"):
        for node_name, node_update in chunk.items():
            if isinstance(node_update, dict):
                accumulated_state.update(node_update)

                # Prepare sanitized summary payload for client
                node_data: dict[str, Any] = {"node": node_name}
                if node_name == "intent_agent":
                    node_data["intent"] = node_update.get("intent")
                    node_data["category"] = node_update.get("category")
                    node_data["missing_fields"] = node_update.get("missing_fields", [])
                    node_data["is_ambiguous"] = node_update.get("is_ambiguous", False)
                elif node_name == "cv_evidence_agent":
                    node_data["has_evidence"] = node_update.get("has_evidence", False)
                    node_data["evidence_status"] = node_update.get("evidence_status")
                    node_data["defect_verified"] = node_update.get("defect_verified")
                    node_data["defect_confidence"] = node_update.get("defect_confidence")
                elif node_name == "gov_intelligence_agent":
                    node_data["authority_name"] = node_update.get("authority_name")
                    node_data["expected_days"] = node_update.get("expected_days")
                    node_data["assigned_officer_tier"] = node_update.get("assigned_officer_tier")
                elif node_name == "formulation_agent":
                    node_data["draft_subject"] = node_update.get("draft_subject")
                    node_data["approval_hash"] = node_update.get("payload_checksum_sha256")
                elif node_name == "submission_agent":
                    node_data["external_grievance_id"] = node_update.get("external_grievance_id")
                elif node_name == "rag_knowledge_agent":
                    node_data["citations_count"] = len(node_update.get("citations", []))

                await ws_manager.broadcast_to_case(
                    case_str,
                    StreamEventType.NODE_COMPLETED,
                    node_data,
                )

    # 5. Persist assistant reply in database
    reply_text = accumulated_state.get("reply_message", "आपकी शिकायत पर कार्यवाही की जा रही है।")
    assistant_msg = Message(case_id=case.id, content=reply_text)
    db.add(assistant_msg)

    # 6. Synchronize database Complaint model
    complaint = existing_complaint
    if not complaint and (accumulated_state.get("category") or accumulated_state.get("intent") == "grievance_filing"):
        complaint = Complaint(
            case_id=case.id,
            user_id=user.id,
            description_original=user_input,
            status=ComplaintStatus.DRAFT,
        )
        db.add(complaint)

    if accumulated_state.get("category") and complaint:
        complaint.category = accumulated_state["category"]

    if complaint:
        entities = accumulated_state.get("extracted_entities", {})
        if entities.get("address"):
            complaint.location_address = entities["address"]
        if entities.get("ward"):
            complaint.location_ward = entities["ward"]

        if accumulated_state.get("draft_description"):
            complaint.description_draft = accumulated_state["draft_description"]
            if complaint.status == ComplaintStatus.DRAFT:
                complaint.status = ComplaintStatus.AWAITING_APPROVAL

        if accumulated_state.get("payload_checksum_sha256"):
            complaint.payload_checksum_sha256 = accumulated_state["payload_checksum_sha256"]

        if accumulated_state.get("citizen_approved") and not complaint.approved_at:
            complaint.approved_at = datetime.now(timezone.utc)
            if complaint.status == ComplaintStatus.AWAITING_APPROVAL:
                complaint.status = ComplaintStatus.APPROVED

        if accumulated_state.get("expected_days"):
            complaint.expected_resolution_days = accumulated_state["expected_days"]

        if accumulated_state.get("assigned_officer_tier"):
            complaint.assigned_officer_tier = accumulated_state["assigned_officer_tier"]

        if accumulated_state.get("external_grievance_id"):
            complaint.external_grievance_id = accumulated_state["external_grievance_id"]
            complaint.status = ComplaintStatus.SUBMITTED
            complaint.submitted_at = datetime.now(timezone.utc)

    db.commit()

    # 7. Stream token chunks for typing animation
    words = reply_text.split(" ")
    step = 4
    for i in range(0, len(words), step):
        chunk_text = " ".join(words[i : i + step]) + (" " if i + step < len(words) else "")
        await ws_manager.broadcast_to_case(
            case_str,
            StreamEventType.MESSAGE_CHUNK,
            {"chunk": chunk_text, "index": i // step},
        )
        await asyncio.sleep(0.01)

    # 8. Broadcast turn completed
    result = {
        "reply_message": reply_text,
        "intent": accumulated_state.get("intent"),
        "category": accumulated_state.get("category"),
        "missing_fields": accumulated_state.get("missing_fields", []),
        "requires_approval": (
            bool(accumulated_state.get("draft_description"))
            and not accumulated_state.get("citizen_approved", False)
            and not accumulated_state.get("external_grievance_id")
        ),
        "draft_description": accumulated_state.get("draft_description"),
        "approval_hash": accumulated_state.get("payload_checksum_sha256"),
        "external_grievance_id": accumulated_state.get("external_grievance_id"),
        "assigned_officer_tier": accumulated_state.get("assigned_officer_tier"),
        "expected_days": accumulated_state.get("expected_days"),
        "first_appellate_authority": accumulated_state.get("first_appellate_authority"),
        "control_room_helpline": accumulated_state.get("control_room_helpline"),
        "citations": accumulated_state.get("citations", []),
        "knowledge_answer": accumulated_state.get("knowledge_answer"),
        "is_ambiguous": accumulated_state.get("is_ambiguous", False),
        "ambiguity_options": accumulated_state.get("ambiguity_options", []),
        "is_out_of_boundary": accumulated_state.get("is_out_of_boundary", False),
        "has_evidence": accumulated_state.get("has_evidence", False),
        "evidence_status": accumulated_state.get("evidence_status"),
        "evidence_quality": accumulated_state.get("evidence_quality"),
        "defect_verified": accumulated_state.get("defect_verified", False),
        "defect_confidence": accumulated_state.get("defect_confidence"),
    }

    await ws_manager.broadcast_to_case(
        case_str,
        StreamEventType.TURN_COMPLETED,
        result,
    )

    return result
