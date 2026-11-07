"""Service orchestrator for the citizen AI assistant."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assistant.extractor import analyze_citizen_intent
from app.modules.assistant.schemas import (
    ChatTurnRequest,
    ChatTurnResponse,
    ComplaintDraftSummary,
)
from app.modules.auth.models import User
from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.jurisdiction.schemas import RoutingRequest, RoutingStatus
from app.modules.jurisdiction.seed_data import PILOT_CATEGORIES
from app.modules.jurisdiction.service import resolve_authority
from app.modules.knowledge.schemas import KnowledgeQuery
from app.modules.knowledge.service import answer_citizen_query


def process_citizen_turn(
    db: Session,
    user: User,
    case_id: UUID,
    payload: ChatTurnRequest,
) -> ChatTurnResponse:
    """Process a single turn of citizen dialogue inside a case."""
    # 1. Multi-tenant case ownership verification
    case = db.get(Case, case_id)
    if case is None or case.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found",
        )

    # 2. Record citizen message
    user_msg = Message(case_id=case.id, content=payload.message)
    db.add(user_msg)
    db.flush()

    # 3. Fetch case history
    history = [m.content for m in case.messages if m.id != user_msg.id]

    # 4. Check existing complaint on case
    existing_complaint = db.scalar(
        select(Complaint)
        .where(Complaint.case_id == case.id)
        .order_by(Complaint.created_at.desc())
    )

    # If already approved or submitted, lock draft modifications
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
                else None
            ),
            channel_name=(
                existing_complaint.channel.name
                if existing_complaint.channel
                else None
            ),
            expected_resolution_days=(
                PILOT_CATEGORIES[existing_complaint.category].expected_days
                if existing_complaint.category in PILOT_CATEGORIES
                else None
            ),
            is_complete=True,
            missing_fields=[],
        )

        return ChatTurnResponse(
            reply=reply_text,
            intent="already_approved",
            action_required="none",
            complaint_draft=draft_summary,
        )

    # 5. Extract intent and slots
    extracted = analyze_citizen_intent(
        current_message=payload.message,
        case_history=history,
        existing_category=existing_complaint.category if existing_complaint else None,
        existing_ward=existing_complaint.location_ward if existing_complaint else None,
        existing_address=existing_complaint.location_address if existing_complaint else None,
    )

    # 6. Out-of-boundary protection
    if extracted.intent == "unsupported":
        reply_text = (
            "JanSaarthi currently supports verified municipal services within Jaipur, Rajasthan. "
            "For grievances in other districts or states, please contact the 24x7 Rajasthan state helpline "
            "at 181 or visit https://sampark.rajasthan.gov.in."
        )
        assistant_msg = Message(case_id=case.id, content=reply_text)
        db.add(assistant_msg)
        db.commit()

        return ChatTurnResponse(
            reply=reply_text,
            intent="unsupported",
            action_required="none",
        )

    # 7. Procedural Knowledge Query (RAG)
    if extracted.intent == "informational":
        knowledge_query = KnowledgeQuery(
            query=payload.message,
            state="Rajasthan",
            district="Jaipur",
            category=extracted.category,
            language=payload.language,
        )
        knowledge_ans = answer_citizen_query(db, knowledge_query)

        assistant_msg = Message(case_id=case.id, content=knowledge_ans.answer)
        db.add(assistant_msg)
        db.commit()

        return ChatTurnResponse(
            reply=knowledge_ans.answer,
            intent="informational",
            citations=knowledge_ans.citations,
            action_required="none",
        )

    # 8. Grievance Filing & Draft Synthesis
    # Create or update complaint draft
    if existing_complaint is None:
        cat_info = PILOT_CATEGORIES.get(extracted.category or "")
        cat_title = cat_info.name_en if cat_info else "Municipal Grievance"

        existing_complaint = Complaint(
            case_id=case.id,
            user_id=user.id,
            category=extracted.category,
            description_original=payload.message,
            description_draft=f"Formal complaint regarding {cat_title}: {payload.message}",
            location_address=extracted.address,
            location_ward=extracted.ward,
            language_code=extracted.language,
            status=ComplaintStatus.DRAFT,
        )
        db.add(existing_complaint)
        db.flush()
    else:
        if extracted.category:
            existing_complaint.category = extracted.category
        if extracted.address:
            existing_complaint.location_address = extracted.address
        if extracted.ward:
            existing_complaint.location_ward = extracted.ward
        db.flush()

    # Determine missing required fields
    missing_fields: list[str] = []
    if not existing_complaint.category:
        missing_fields.append("category")
    if not existing_complaint.location_address:
        missing_fields.append("location_address")
    if not existing_complaint.location_ward:
        missing_fields.append("location_ward")

    cat_info = PILOT_CATEGORIES.get(existing_complaint.category or "")
    cat_label = cat_info.name_en if cat_info else "the reported issue"

    if missing_fields:
        if "location_ward" in missing_fields and "location_address" in missing_fields:
            if extracted.language == "hi":
                reply_text = (
                    f"मैंने आपकी {cat_label} संबंधी समस्या नोट कर ली है। "
                    "उचित नगर निगम ज़ोन व वार्ड में शिकायत भेजने के लिए कृपया अपनी "
                    "कॉलोनी / सड़क का नाम तथा वार्ड नंबर (जैसे: Ward 24, मानसरोवर) बताएं।"
                )
            else:
                reply_text = (
                    f"I have noted your report regarding {cat_label}. "
                    "To route this complaint to the responsible Municipal Zone, please specify "
                    "your **Ward Number** (e.g., Ward 24) and street address or nearby landmark."
                )
        elif "location_ward" in missing_fields:
            if extracted.language == "hi":
                reply_text = (
                    "कृपया अपना नगर निगम वार्ड नंबर (जैसे: Ward 24) बताएं, "
                    "ताकि संबंधित कनिष्ठ अभियंता (JEN) को शिकायत आवंटित की जा सके।"
                )
            else:
                reply_text = (
                    "Could you please specify your **Municipal Ward Number** (e.g., Ward 24)? "
                    "This is required by Jaipur Municipal Corporation to dispatch the local maintenance crew."
                )
        else:
            if extracted.language == "hi":
                reply_text = "कृपया सटीक स्थान, सड़क या मकान नंबर बताएं जहां यह समस्या स्थित है।"
            else:
                reply_text = "Please provide the exact street address or nearby landmark where this issue is located."

        action_required = "provide_clarification"
        is_complete = False
        authority_name = None
        channel_name = None
        expected_days = cat_info.expected_days if cat_info else None

    else:
        # All required fields present -> Deterministically resolve authority
        routing_req = RoutingRequest(
            category=existing_complaint.category or "",
            state="Rajasthan",
            district="Jaipur",
            ward=existing_complaint.location_ward,
            address=existing_complaint.location_address,
        )
        routing_result = resolve_authority(db, routing_req)

        if routing_result.status == RoutingStatus.RESOLVED and routing_result.authority:
            existing_complaint.authority_id = routing_result.authority.id
            if routing_result.channel:
                existing_complaint.channel_id = routing_result.channel.id
            db.flush()

            authority_name = routing_result.authority.name
            channel_name = routing_result.channel.name if routing_result.channel else "Direct Portal"
            expected_days = routing_result.expected_resolution_days

            if extracted.language == "hi":
                reply_text = (
                    f"मैंने **{authority_name}** के लिए औपचारिक शिकायत प्रारूप तैयार कर लिया है:\n"
                    f"- **श्रेणी**: {cat_label}\n"
                    f"- **स्थान**: {existing_complaint.location_address}, {existing_complaint.location_ward}\n"
                    f"- **जिम्मेदार प्राधिकरण**: {authority_name}\n"
                    f"- **निवारण समय सीमा (SLA)**: {expected_days} कार्य दिवस\n"
                    f"- **पोर्टल माध्यम**: {channel_name}\n\n"
                    "कृपया नीचे दिए गए ड्राफ्ट की समीक्षा करें। जब आप संतुष्ट हों, तो "
                    "शिकायत को आधिकारिक रूप से स्वीकृत (Approve) करें।"
                )
            else:
                reply_text = (
                    f"I have prepared a formal complaint draft for **{authority_name}**:\n"
                    f"- **Category**: {cat_label}\n"
                    f"- **Location**: {existing_complaint.location_address}, {existing_complaint.location_ward}\n"
                    f"- **Responsible Authority**: {authority_name}\n"
                    f"- **Official SLA**: {expected_days} working days\n"
                    f"- **Submission Channel**: {channel_name}\n\n"
                    "Please review the draft summary below. Once approved, the complaint will be locked "
                    "and queued for official submission."
                )

            action_required = "review_and_approve"
            is_complete = True
        else:
            reply_text = (
                f"Could not automatically resolve authority: {routing_result.reason}. "
                "Please verify your ward and colony name in Jaipur."
            )
            action_required = "provide_clarification"
            is_complete = False
            authority_name = None
            channel_name = None
            expected_days = cat_info.expected_days if cat_info else None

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
        authority_name=authority_name,
        channel_name=channel_name,
        expected_resolution_days=expected_days,
        is_complete=is_complete,
        missing_fields=missing_fields,
    )

    return ChatTurnResponse(
        reply=reply_text,
        intent="grievance_filing",
        complaint_draft=draft_summary,
        action_required=action_required,
    )
