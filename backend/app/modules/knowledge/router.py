from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.knowledge_ingestion.index import ingest_all_approved_sources
from app.modules.knowledge import service
from app.modules.knowledge.schemas import (
    DocumentChunkResponse,
    GovernmentDocumentResponse,
    KnowledgeAnswer,
    KnowledgeQuery,
)

router = APIRouter(prefix="/knowledge", tags=["Knowledge & RAG"])


@router.post(
    "/ask",
    response_model=KnowledgeAnswer,
    summary="Ask a procedural question grounded in official government sources",
)
def ask_question(
    query_payload: KnowledgeQuery,
    db: Session = Depends(get_db),
) -> KnowledgeAnswer:
    """Answer a citizen's procedural inquiry grounded strictly in verified official documents."""
    return service.answer_citizen_query(db, query_payload)


@router.get(
    "/documents",
    response_model=list[GovernmentDocumentResponse],
    summary="List all verified official government documents",
)
def list_documents(
    db: Session = Depends(get_db),
) -> list[GovernmentDocumentResponse]:
    """Return all ingested government documents with their metadata and chunk counts."""
    docs = service.list_documents(db)
    return [
        GovernmentDocumentResponse(
            id=d.id,
            source_id=d.source_id,
            title=d.title,
            source_url=d.source_url,
            source_type=d.source_type,
            language=d.language,
            version=d.version,
            verification_status=d.verification_status,
            created_at=d.created_at,
            chunk_count=len(d.chunks),
        )
        for d in docs
    ]


@router.get(
    "/documents/{document_id}",
    response_model=GovernmentDocumentResponse,
    summary="Get details of a specific government document",
)
def get_document(
    document_id: UUID,
    db: Session = Depends(get_db),
) -> GovernmentDocumentResponse:
    """Return details and chunk count for a specific document."""
    doc = service.get_document(db, document_id)
    return GovernmentDocumentResponse(
        id=doc.id,
        source_id=doc.source_id,
        title=doc.title,
        source_url=doc.source_url,
        source_type=doc.source_type,
        language=doc.language,
        version=doc.version,
        verification_status=doc.verification_status,
        created_at=doc.created_at,
        chunk_count=len(doc.chunks),
    )


@router.get(
    "/documents/{document_id}/chunks",
    response_model=list[DocumentChunkResponse],
    summary="List all chunks of a specific document",
)
def get_document_chunks(
    document_id: UUID,
    db: Session = Depends(get_db),
) -> list[DocumentChunkResponse]:
    """Return all parsed and indexed chunks belonging to a document."""
    chunks = service.get_document_chunks(db, document_id)
    return [DocumentChunkResponse.model_validate(c) for c in chunks]


@router.post(
    "/ingest-curated",
    response_model=list[GovernmentDocumentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ingest or refresh all curated official pilot documents",
)
def ingest_curated_corpus(
    db: Session = Depends(get_db),
) -> list[GovernmentDocumentResponse]:
    """Ingest, parse, chunk, embed and index the verified pilot corpus."""
    docs = ingest_all_approved_sources(db)
    return [
        GovernmentDocumentResponse(
            id=d.id,
            source_id=d.source_id,
            title=d.title,
            source_url=d.source_url,
            source_type=d.source_type,
            language=d.language,
            version=d.version,
            verification_status=d.verification_status,
            created_at=d.created_at,
            chunk_count=len(d.chunks),
        )
        for d in docs
    ]
