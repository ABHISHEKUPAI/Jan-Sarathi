"""Text normalization utilities for government knowledge processing."""

import re
import unicodedata


def normalize_text(text: str) -> str:
    """Normalize text using Unicode NFC and standardized whitespace cleanup."""
    if not text:
        return ""

    # Normalize to Unicode NFC (canonical decomposition followed by canonical composition)
    text = unicodedata.normalize("NFC", text)

    # Standardize CRLF to LF
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Strip whitespace per line and collapse multiple horizontal spaces
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)

    # Clean redundant blank lines (more than two consecutive newlines to two)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()
