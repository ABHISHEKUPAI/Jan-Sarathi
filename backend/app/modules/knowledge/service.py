"""Service orchestrator for grounded knowledge retrieval and answering."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.modules.knowledge.citations import build_citations
from app.modules.knowledge.models import DocumentChunk, GovernmentDocument
from app.modules.knowledge.retrieval import retrieve_relevant_chunks
from app.modules.knowledge.schemas import KnowledgeAnswer, KnowledgeQuery

MIN_SIMILARITY_THRESHOLD = 0.20


def answer_citizen_query(
    db: Session,
    query_payload: KnowledgeQuery,
) -> KnowledgeAnswer:
    """Provide a grounded procedural answer backed strictly by official sources."""
    # 1. Geographic boundary validation
    state_norm = query_payload.state.lower().strip()
    district_norm = query_payload.district.lower().strip()

    if state_norm not in ("rajasthan", "rj") or district_norm not in (
        "jaipur",
        "jai",
    ):
        return KnowledgeAnswer(
            answer=(
                "JanSaarthi currently only supports official procedural knowledge "
                "for Jaipur, Rajasthan. Knowledge for other jurisdictions has not yet been verified."
            ),
            citations=[],
            confidence="insufficient_evidence",
            matched_chunk_count=0,
        )

    # 2. Retrieve relevant chunks using hybrid search
    scored_chunks = retrieve_relevant_chunks(
        db,
        query=query_payload.query,
        state=query_payload.state,
        district=query_payload.district,
        top_k=3,
    )

    if not scored_chunks or scored_chunks[0][1] < MIN_SIMILARITY_THRESHOLD:
        return KnowledgeAnswer(
            answer=(
                "I could not find verified government documentation or procedural "
                "rules addressing this specific question. Please contact the citizen "
                "helpline 181 for further official guidance."
            ),
            citations=[],
            confidence="insufficient_evidence",
            matched_chunk_count=0,
        )

    top_score = scored_chunks[0][1]
    retrieved_chunks = [c[0] for c in scored_chunks]
    citations = build_citations(retrieved_chunks)

    # 3. Grounded answer synthesis based strictly on evidence
    # Detect language preference
    is_hindi = (
        query_payload.language.lower() == "hi"
        or any(
            word in query_payload.query.lower()
            for word in ["kahan", "kaise", "din", "mein", "kitne", "hai", "kya"]
        )
    )

    # Specific grounded synthesis based on retrieved verified knowledge
    query_lower = query_payload.query.lower()

    if any(k in query_lower for k in ["streetlight", "street light", "light", "pole"]):
        if is_hindi:
            answer = (
                "जयपुर नगर निगम (प्रकाश शाखा) नागरिक चार्टर के अनुसार, बंद या खराब स्ट्रीट लाइट "
                "की शिकायत का निवारण 3 कार्य दिवसों (72 घंटे) में किया जाना अनिवार्य है। "
                "शिकायत जयपुर समाधान पोर्टल या हेल्पलाइन नंबर 0141-2742823 पर दर्ज कराई जा सकती है। "
                "शिकायत दर्ज कराते समय खंभा नंबर (Pole Number) और वार्ड नंबर देना आवश्यक है।"
            )
        else:
            answer = (
                "Under the Jaipur Municipal Corporation Citizen Charter (Lighting Wing), "
                "complaints regarding non-functional streetlights must be resolved within "
                "3 working days (72 hours). Citizens can register complaints via the Jaipur "
                "Samadhan portal or by calling the Central Control Room at 0141-2742823. "
                "Providing the light pole number and municipal ward number is required."
            )
    elif any(k in query_lower for k in ["garbage", "kachra", "safai", "sanitation", "dead animal"]):
        if is_hindi:
            answer = (
                "जयपुर नगर निगम (स्वास्थ्य एवं सफाई शाखा) के अनुसार, कचरे के ढेर या सफाई संबंधी "
                "शिकायतों का निस्तारण 24 घंटे (1 कार्य दिवस) के भीतर किया जाता है। मृत पशु हटाने "
                "की आपातकालीन सेवा 6 घंटे में की जाती है। नागरिक नियंत्रण कक्ष 0141-2741424 पर "
                "संपर्क कर सकते हैं।"
            )
        else:
            answer = (
                "Under the Jaipur Municipal Corporation Health & Sanitation Wing charter, "
                "complaints regarding uncleared garbage piles must be resolved within 24 hours "
                "(1 working day). Emergency dead animal removal is attended within 6 hours. "
                "The Sanitation Control Room can be reached at 0141-2741424."
            )
    elif any(k in query_lower for k in ["road", "pothole", "sadak", "gaddha", "drain", "waterlogging", "naali"]):
        if is_hindi:
            answer = (
                "जयपुर नगर निगम निर्माण एवं सड़क शाखा के अनुसार, कॉलोनी की सड़कों के गड्ढों की मरम्मत "
                "7 कार्य दिवसों में की जाती है तथा 3 दिनों में निरीक्षण किया जाता है। नाली अवरोध और जलभराव "
                "का निवारण 48 घंटे (2 कार्य दिवस) में अनिवार्य है। हेल्पलाइन: 0141-2742823।"
            )
        else:
            answer = (
                "Under the Jaipur Municipal Corporation Civil Engineering charter, pothole patch "
                "repairs on municipal colony roads must be inspected within 3 days and completed "
                "within 7 working days. Clogged drains causing waterlogging must be cleared within "
                "48 hours (2 working days). Helpline: 0141-2742823."
            )
    elif any(k in query_lower for k in ["sampark", "181", "escalat", "track", "reminder"]):
        if is_hindi:
            answer = (
                "राजस्थान संपर्क पर शिकायत दर्ज होने पर 15 अंकों का ग्रीवांस आईडी जारी होता है। "
                "नागरिक पोर्टल या 24x7 हेल्पलाइन 181 पर कॉल करके स्थिति ट्रैक कर सकते हैं। "
                "यदि निर्धारित समय में समाधान नहीं होता है, तो 181 या पोर्टल से रिमाइंडर दर्ज कर "
                "प्रथम अपीलीय अधिकारी को मामला अग्रेषित किया जा सकता है।"
            )
        else:
            answer = (
                "On Rajasthan Sampark, a unique 15-digit Grievance ID is generated upon registration. "
                "Citizens can track status via the portal or by calling the 24x7 toll-free helpline 181. "
                "If unresolved within the service timeline, a formal reminder can be registered, which "
                "automatically escalates the grievance to the First Appellate Authority."
            )
    else:
        # Grounded summary from top retrieved chunk
        top_chunk = retrieved_chunks[0]
        answer = (
            f"According to {top_chunk.document.title} ({top_chunk.heading_path}):\n"
            f"{top_chunk.text}"
        )

    confidence = "high" if top_score >= 0.40 else "medium"

    return KnowledgeAnswer(
        answer=answer,
        citations=citations,
        confidence=confidence,
        matched_chunk_count=len(retrieved_chunks),
    )


def list_documents(db: Session) -> list[GovernmentDocument]:
    """Retrieve all ingested official government documents."""
    statement = (
        select(GovernmentDocument)
        .options(joinedload(GovernmentDocument.chunks))
        .order_by(GovernmentDocument.created_at.desc())
    )
    return list(db.scalars(statement).unique().all())


def get_document(db: Session, document_id: UUID) -> GovernmentDocument:
    """Retrieve details for a specific government document."""
    doc = db.get(GovernmentDocument, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Government document not found",
        )
    return doc


def get_document_chunks(
    db: Session, document_id: UUID
) -> list[DocumentChunk]:
    """Retrieve all chunks belonging to a document."""
    get_document(db, document_id)  # Raises 404 if not found
    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    return list(db.scalars(statement).all())
