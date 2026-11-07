"""Ingestion and indexing coordinator for verified government documents."""

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.knowledge_ingestion.chunk import chunk_sections
from app.knowledge_ingestion.embed import generate_embedding
from app.knowledge_ingestion.parse import parse_sections
from app.knowledge_ingestion.sources import APPROVED_SOURCES, ApprovedSource
from app.modules.jurisdiction.models import Authority, Jurisdiction
from app.modules.knowledge.models import DocumentChunk, GovernmentDocument


def ingest_source(db: Session, source: ApprovedSource) -> GovernmentDocument:
    """Ingest, parse, chunk, embed, and index a single approved government source."""
    content_hash = hashlib.sha256(source.raw_content.encode("utf-8")).hexdigest()

    doc = db.scalar(
        select(GovernmentDocument).where(
            GovernmentDocument.source_id == source.source_id
        )
    )

    # Resolve authority and jurisdiction
    authority_id = None
    if source.authority_code:
        auth = db.scalar(
            select(Authority).where(Authority.code == source.authority_code)
        )
        if auth:
            authority_id = auth.id

    jurisdiction = db.scalar(
        select(Jurisdiction).where(
            Jurisdiction.code == source.jurisdiction_code
        )
    )
    jurisdiction_id = jurisdiction.id if jurisdiction else None

    if doc is None:
        doc = GovernmentDocument(
            source_id=source.source_id,
            title=source.title,
            authority_id=authority_id,
            jurisdiction_id=jurisdiction_id,
            source_url=source.source_url,
            source_type=source.source_type,
            language=source.language,
            version=source.version,
            content_hash=content_hash,
            verification_status="verified",
        )
        db.add(doc)
        db.flush()
    else:
        # Check if content has changed
        if doc.content_hash == content_hash:
            return doc

        doc.title = source.title
        doc.source_url = source.source_url
        doc.version = source.version
        doc.content_hash = content_hash
        doc.authority_id = authority_id
        doc.jurisdiction_id = jurisdiction_id

        # Clear existing chunks for re-indexing
        for chunk in doc.chunks:
            db.delete(chunk)
        db.flush()

    # Parse and chunk
    sections = parse_sections(source.raw_content)
    chunks = chunk_sections(sections)

    for chunk in chunks:
        embedding = generate_embedding(chunk.text)
        doc_chunk = DocumentChunk(
            document_id=doc.id,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            heading_path=chunk.heading_path,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            language=source.language,
            embedding=embedding,
        )
        db.add(doc_chunk)

    db.commit()
    db.refresh(doc)
    return doc


def ingest_all_approved_sources(db: Session) -> list[GovernmentDocument]:
    """Ingest and index all curated sources for the Rajasthan/Jaipur pilot."""
    docs = []
    for source in APPROVED_SOURCES:
        docs.append(ingest_source(db, source))
    return docs
