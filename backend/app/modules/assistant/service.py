"""Service orchestrator for the citizen AI assistant."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.service import execute_agentic_case_turn
from app.modules.assistant.category_schemas import build_structured_display_fields
from app.modules.assistant.schemas import (
    ChatTurnRequest,
    ChatTurnResponse,
    ComplaintDraftSummary,
    StructuredFieldItem,
)
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.jurisdiction.schemas import RoutingRequest, RoutingStatus
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES
from app.modules.jurisdiction.service import resolve_authority
from app.modules.knowledge.schemas import SourceCitation


def process_citizen_turn(
    db: Session,
    user: User,
    case_id: UUID,
    payload: ChatTurnRequest,
) -> ChatTurnResponse:
    """Process a single turn of citizen dialogue inside a case using LangGraph multi-agent core."""
    # 1. Multi-tenant case ownership verification
    case = db.get(Case, case_id)
    if case is None or case.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    # 2. Check existing complaint on case - lock if already approved or submitted
    existing_complaint = db.scalar(
        select(Complaint)
        .where(Complaint.case_id == case.id)
        .order_by(Complaint.created_at.desc())
    )

    if existing_complaint and existing_complaint.status in (
        ComplaintStatus.APPROVED,
        ComplaintStatus.SUBMITTED,
        ComplaintStatus.CLOSED,
    ):
        if existing_complaint.status == ComplaintStatus.SUBMITTED:
            reply_text = (
                f"Your formal complaint for {existing_complaint.category or 'Grievance'} has been "
                f"officially submitted under Grievance ID '{existing_complaint.external_grievance_id}'. "
                f"Assigned to {existing_complaint.assigned_officer_tier or 'the nodal officer'}. "
                "Further automated draft modifications are locked to preserve audit integrity. "
                "You can track the live status or lodge a 181 Reminder if resolution is delayed."
            )
        else:
            reply_text = (
                f"The formal complaint for this case ({existing_complaint.category or 'Grievance'}) has already been "
                f"approved with status '{existing_complaint.status.value}'. "
                "Further automated draft modifications are locked to preserve audit integrity. "
                "You can track the progress of your grievance via Rajasthan Sampark Helpline 181 "
                "or the Jaipur Samadhan portal."
            )
        assistant_msg = Message(case_id=case.id, content=reply_text)
        db.add(assistant_msg)
        db.commit()

        draft_summary = ComplaintDraftSummary(
            id=existing_complaint.id,
            case_id=case.id,
            category=existing_complaint.category,
            status=existing_complaint.status,
            location_address=existing_complaint.location_address,
            location_ward=existing_complaint.location_ward,
            authority_name=(
                existing_complaint.authority.name
                if existing_complaint.authority
                else "Jaipur Municipal Corporation"
            ),
            channel_name=(
                existing_complaint.channel.name
                if existing_complaint.channel
                else "Direct Portal"
            ),
            expected_resolution_days=(
                PILOT_CATEGORIES[existing_complaint.category].expected_days
                if existing_complaint.category in PILOT_CATEGORIES
                else existing_complaint.expected_resolution_days
            ),
            is_complete=True,
            missing_fields=[],
            draft_description=existing_complaint.description_draft,
            payload_checksum_sha256=existing_complaint.payload_checksum_sha256,
            assigned_officer_tier=existing_complaint.assigned_officer_tier,
        )

        return ChatTurnResponse(
            reply=reply_text,
            intent="already_approved",
            action_required="none",
            complaint_draft=draft_summary,
        )

    # 3. Execute LangGraph Multi-Agent turn
    turn_result = execute_agentic_case_turn(
        db=db,
        user=user,
        case_id=case.id,
        user_input=payload.message,
        offer_proof=payload.offer_proof,
    )

    # 4. Check if complaint was created/updated on this case
    complaint = db.scalar(
        select(Complaint)
        .where(Complaint.case_id == case.id)
        .order_by(Complaint.created_at.desc())
    )

    # 5. Resolve specific authority wing and attach if category is known
    authority_name = turn_result.get("authority_name") or "Jaipur Municipal Corporation"
    channel_name = "Jaipur Samadhan Portal"
    if complaint and complaint.category:
        routing_req = RoutingRequest(
            category=complaint.category,
            state="Rajasthan",
            district="Jaipur",
            ward=complaint.location_ward,
            address=complaint.location_address,
        )
        routing_res = resolve_authority(db, routing_req)
        if routing_res.status == RoutingStatus.RESOLVED and routing_res.authority:
            complaint.authority_id = routing_res.authority.id
            if routing_res.channel:
                complaint.channel_id = routing_res.channel.id
            authority_name = routing_res.authority.name
            channel_name = routing_res.channel.name if routing_res.channel else channel_name
            db.flush()

    # 6. Dynamically auto-title the case if it has a default/generic title
    if turn_result.get("category"):
        cat_key = turn_result["category"]
        cat_info = PILOT_CATEGORIES.get(cat_key)
        cat_name = (
            cat_info.name_en
            if cat_info
            else cat_key.replace("_", " ").title()
        )
        if case.title in ("New Citizen Inquiry", "Municipal Grievance", "") or case.title.lower().startswith("new case"):
            loc_label = ""
            if complaint and complaint.location_address:
                loc_label = f" in {complaint.location_address}"
            elif complaint and complaint.location_ward:
                loc_label = f" in {complaint.location_ward}"
            case.title = f"{cat_name}{loc_label}"[:200]
            db.commit()

    # 7. Formulate draft summary
    draft_summary = None
    turn_intent = turn_result.get("intent") or "grievance_filing"
    action_required = "none"

    if turn_intent in ("informational", "unsupported"):
        action_required = "none"
        draft_summary = None
    elif complaint and complaint.category:
        missing = list(turn_result.get("missing_fields") or [])
        if not complaint.location_address and "location_address" not in missing:
            missing.append("location_address")
        if not complaint.location_ward and "location_ward" not in missing:
            missing.append("location_ward")

        is_complete = bool(turn_result.get("requires_approval") or (not missing and complaint.description_draft))

        if is_complete:
            action_required = "review_and_approve"
        else:
            action_required = "provide_clarification"

        raw_structured = turn_result.get("structured_fields") or build_structured_display_fields(
            complaint.category,
            complaint.structured_payload,
            lang=payload.language,
        )
        structured_items = [StructuredFieldItem(**item) for item in raw_structured]

        draft_summary = ComplaintDraftSummary(
            id=complaint.id,
            case_id=case.id,
            category=complaint.category,
            status=ComplaintStatus.DRAFT if complaint.status in (ComplaintStatus.DRAFT, ComplaintStatus.AWAITING_APPROVAL) else complaint.status,
            location_address=complaint.location_address,
            location_ward=complaint.location_ward,
            authority_name=authority_name,
            channel_name=channel_name,
            expected_resolution_days=turn_result.get("expected_days") or complaint.expected_resolution_days,
            is_complete=is_complete,
            missing_fields=missing,
            structured_fields=structured_items,
            draft_description=turn_result.get("draft_description") or complaint.description_draft,
            payload_checksum_sha256=turn_result.get("approval_hash") or complaint.payload_checksum_sha256,
            assigned_officer_tier=turn_result.get("assigned_officer_tier") or complaint.assigned_officer_tier,
            first_appellate_authority=turn_result.get("first_appellate_authority"),
        )
        if complaint.status == ComplaintStatus.AWAITING_APPROVAL:
            complaint.status = ComplaintStatus.DRAFT
            db.commit()
    elif turn_result.get("missing_fields"):
        action_required = "provide_clarification"

    # 8. Convert citations if any
    citations_out = []
    for c in turn_result.get("citations", []):
        citations_out.append(
            SourceCitation(
                document_title=c.get("document_title", c.get("title", "Official Citizen Charter")),
                source_url=c.get("source_url", "https://sampark.rajasthan.gov.in"),
                heading_path=c.get("heading_path"),
                page_number=c.get("page_number"),
                authority_name=c.get("authority_name"),
            )
        )

    return ChatTurnResponse(
        reply=turn_result.get("reply_message", "आपकी शिकायत पर कार्यवाही की जा रही है।"),
        intent=turn_intent,
        next_step=turn_result.get("next_step"),
        citations=citations_out,
        complaint_draft=draft_summary,
        action_required=action_required,
    )
