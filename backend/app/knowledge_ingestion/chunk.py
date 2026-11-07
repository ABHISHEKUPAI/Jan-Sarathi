"""Semantic chunking preserving section hierarchy and page metadata."""

from dataclasses import dataclass

from app.knowledge_ingestion.normalize import normalize_text
from app.knowledge_ingestion.parse import ParsedSection


@dataclass
class SemanticChunk:
    chunk_index: int
    text: str
    heading_path: str
    page_start: int | None
    page_end: int | None


def chunk_sections(
    sections: list[ParsedSection],
    max_chunk_chars: int = 1200,
    min_chunk_chars: int = 150,
) -> list[SemanticChunk]:
    """Break parsed sections into semantic chunks while keeping headings attached."""
    chunks: list[SemanticChunk] = []
    chunk_index = 0

    for section in sections:
        cleaned_content = normalize_text(section.content)
        if not cleaned_content:
            continue

        paragraphs = cleaned_content.split("\n\n")
        current_chunk_text = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current_chunk_text) + len(para) < max_chunk_chars:
                if current_chunk_text:
                    current_chunk_text += "\n\n" + para
                else:
                    current_chunk_text = para
            else:
                if len(current_chunk_text) >= min_chunk_chars:
                    # Flush current chunk
                    full_chunk = f"[{section.heading_path}]\n{current_chunk_text}"
                    chunks.append(
                        SemanticChunk(
                            chunk_index=chunk_index,
                            text=full_chunk,
                            heading_path=section.heading_path,
                            page_start=section.page_number,
                            page_end=section.page_number,
                        )
                    )
                    chunk_index += 1
                current_chunk_text = para

        if current_chunk_text:
            full_chunk = f"[{section.heading_path}]\n{current_chunk_text}"
            chunks.append(
                SemanticChunk(
                    chunk_index=chunk_index,
                    text=full_chunk,
                    heading_path=section.heading_path,
                    page_start=section.page_number,
                    page_end=section.page_number,
                )
            )
            chunk_index += 1

    return chunks
