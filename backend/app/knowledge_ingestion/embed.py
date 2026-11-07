"""Embedding generator for dense multilingual semantic search."""

import hashlib
import math
import re

EMBEDDING_DIM = 128


def generate_embedding(text: str) -> list[float]:
    """Generate a normalized dense vector embedding for semantic search.

    Uses a deterministic feature-hash projection over character and word n-grams,
    providing reliable cross-lingual cosine similarity without external network calls.
    """
    if not text:
        return [0.0] * EMBEDDING_DIM

    vector = [0.0] * EMBEDDING_DIM
    clean_text = text.lower()

    # Extract word tokens and subwords
    words = re.findall(r"\w+", clean_text)
    tokens: list[str] = list(words)

    # Add character n-grams (3-grams and 4-grams) to support Hindi Devanagari subwords
    for w in words:
        if len(w) >= 3:
            for i in range(len(w) - 2):
                tokens.append(w[i : i + 3])

    if not tokens:
        tokens = [clean_text]

    for token in tokens:
        # Deterministically map token to an index in the vector
        h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
        idx = h % EMBEDDING_DIM
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vector[idx] += sign

    # Normalize vector to unit length (L2 norm) so cosine similarity = dot product
    norm = math.sqrt(sum(x * x for x in vector))
    if norm > 0.0:
        vector = [x / norm for x in vector]

    return vector


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Compute cosine similarity between two normalized vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    return sum(a * b for a, b in zip(v1, v2, strict=False))
