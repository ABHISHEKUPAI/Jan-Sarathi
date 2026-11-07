"""Hybrid retrieval combining dense semantic vectors and keyword matching."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.knowledge_ingestion.embed import cosine_similarity, generate_embedding
from app.modules.jurisdiction.models import Jurisdiction
from app.modules.knowledge.models import DocumentChunk, GovernmentDocument


def retrieve_relevant_chunks(
    db: Session,
    query: str,
    state: str = "Rajasthan",
    district: str = "Jaipur",
    top_k: int = 4,
) -> list[tuple[DocumentChunk, float]]:
    """Retrieve top-scoring chunks using hybrid search and geographic filtering."""
    query_vec = generate_embedding(query)
    query_words = [w.lower() for w in re.findall(r"\w+", query) if len(w) > 2]

    # Join with document to enforce state-level boundary filter
    statement = (
        select(DocumentChunk)
        .join(GovernmentDocument)
        .outerjoin(Jurisdiction, GovernmentDocument.jurisdiction_id == Jurisdiction.id)
        .options(
            joinedload(DocumentChunk.document).joinedload(
                GovernmentDocument.authority
            )
        )
    )

    chunks = db.scalars(statement).all()
    if not chunks:
        return []

    scored_candidates: list[tuple[DocumentChunk, float]] = []

    for chunk in chunks:
        # Geographic boundary filter: must be RJ or universal
        if (
            chunk.document.jurisdiction
            and chunk.document.jurisdiction.state_code != "RJ"
        ):
            continue

        # 1. Semantic dense score
        semantic_score = 0.0
        if chunk.embedding:
            semantic_score = cosine_similarity(query_vec, chunk.embedding)

        # 2. Sparse keyword score
        chunk_text_lower = chunk.text.lower()
        heading_lower = (chunk.heading_path or "").lower()

        keyword_matches = 0
        if query_words:
            for word in query_words:
                if word in chunk_text_lower or word in heading_lower:
                    keyword_matches += 1
            keyword_score = keyword_matches / len(query_words)
        else:
            keyword_score = 0.0

        # 3. Hybrid fusion (weighted blend)
        hybrid_score = 0.6 * semantic_score + 0.4 * keyword_score
        scored_candidates.append((chunk, hybrid_score))

    # Sort descending by hybrid score
    scored_candidates.sort(key=lambda x: x[1], reverse=True)

    return scored_candidates[:top_k]
