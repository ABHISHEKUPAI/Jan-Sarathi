"""Citation builder and validator for grounded responses."""

from app.modules.knowledge.models import DocumentChunk
from app.modules.knowledge.schemas import SourceCitation


def build_citations(chunks: list[DocumentChunk]) -> list[SourceCitation]:
    """Construct verifiable source citation objects strictly from retrieved chunks."""
    citations: list[SourceCitation] = []
    seen: set[tuple[str, str | None, int | None]] = set()

    for chunk in chunks:
        key = (chunk.document.source_id, chunk.heading_path, chunk.page_start)
        if key not in seen:
            seen.add(key)
            auth_name = (
                chunk.document.authority.name
                if chunk.document.authority
                else "Government of Rajasthan"
            )
            citations.append(
                SourceCitation(
                    document_title=chunk.document.title,
                    source_url=chunk.document.source_url,
                    heading_path=chunk.heading_path,
                    page_number=chunk.page_start,
                    authority_name=auth_name,
                )
            )

    return citations
