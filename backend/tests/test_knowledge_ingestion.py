"""Unit tests for knowledge ingestion: normalization, parsing, chunking, and embedding."""

from app.knowledge_ingestion.chunk import chunk_sections
from app.knowledge_ingestion.embed import cosine_similarity, generate_embedding
from app.knowledge_ingestion.normalize import normalize_text
from app.knowledge_ingestion.parse import parse_sections


def test_normalize_text():
    raw = "   Municipal   Corporation    of   Jaipur  "
    normalized = normalize_text(raw)
    assert normalized == "Municipal Corporation of Jaipur"

    multiline = "Line 1   \n\n\n\n   Line 2  "
    norm_multiline = normalize_text(multiline)
    assert norm_multiline == "Line 1\n\nLine 2"


def test_normalize_text_unicode_nfc():
    # Decomposed devanagari vs composed NFC
    text_decomposed = "क" + "\u0301"
    normalized = normalize_text(text_decomposed)
    assert isinstance(normalized, str)
    assert len(normalized) > 0


def test_parse_sections():
    markdown = """
# Chapter 1: Overview
This is chapter 1 overview text.

## Section 1.1: Timelines
Timelines are 3 days.

# Chapter 2: Escalations
Escalate to helpline 181.
"""
    sections = parse_sections(markdown)
    assert len(sections) == 3
    assert sections[0].heading_path == "Chapter 1: Overview"
    assert sections[0].page_number == 1
    assert "chapter 1 overview" in sections[0].content.lower()

    assert sections[1].heading_path == "Section 1.1: Timelines"
    assert "3 days" in sections[1].content

    assert sections[2].heading_path == "Chapter 2: Escalations"
    assert "181" in sections[2].content


def test_chunk_sections():
    markdown = """
# Section 1: Public Services
Jaipur Municipal Corporation handles public lighting, waste disposal, and local roads in Jaipur.
This is a detailed guideline about municipal responsibilities across the city.
"""
    sections = parse_sections(markdown)
    chunks = chunk_sections(sections, max_chunk_chars=500, min_chunk_chars=50)

    assert len(chunks) >= 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].heading_path == "Section 1: Public Services"
    assert "Jaipur Municipal Corporation" in chunks[0].text


def test_generate_embedding_and_cosine():
    text_a = "streetlight maintenance repair in jaipur"
    text_b = "broken street lamp pole light"
    text_c = "agricultural crop insurance scheme in punjab"

    vec_a = generate_embedding(text_a)
    vec_b = generate_embedding(text_b)
    vec_c = generate_embedding(text_c)

    assert len(vec_a) == 128
    assert len(vec_b) == 128
    assert len(vec_c) == 128

    sim_ab = cosine_similarity(vec_a, vec_b)
    sim_ac = cosine_similarity(vec_a, vec_c)

    # Similar domain (lighting/lamps) should score significantly higher than unrelated topic
    assert sim_ab > sim_ac
    assert -1.0 <= sim_ab <= 1.0
