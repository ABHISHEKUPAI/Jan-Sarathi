from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SourceCitation(BaseModel):
    """Verifiable reference to an official government document source."""

    document_title: str
    source_url: str
    heading_path: str | None = None
    page_number: int | None = None
    authority_name: str | None = None


class KnowledgeQuery(BaseModel):
    """Citizen procedural inquiry."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    query: str = Field(min_length=3, max_length=1000)
    state: str = Field(default="Rajasthan", max_length=100)
    district: str = Field(default="Jaipur", max_length=100)
    category: str | None = Field(default=None, max_length=100)
    language: str = Field(default="en", max_length=10)


class KnowledgeAnswer(BaseModel):
    """Grounded procedural answer with verifiable official citations."""

    answer: str
    citations: list[SourceCitation]
    confidence: str
    matched_chunk_count: int


class DocumentChunkResponse(BaseModel):
    """Extracted text chunk from an official source."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    chunk_index: int
    text: str
    heading_path: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    language: str


class GovernmentDocumentResponse(BaseModel):
    """Official government source document details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: str
    title: str
    source_url: str
    source_type: str
    language: str
    version: str
    verification_status: str
    created_at: datetime
    chunk_count: int | None = None
