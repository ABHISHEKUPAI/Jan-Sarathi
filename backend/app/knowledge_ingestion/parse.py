"""Structural section parser for markdown and heading-based documents."""

import re
from dataclasses import dataclass


@dataclass
class ParsedSection:
    heading_path: str
    content: str
    page_number: int | None = None


def parse_sections(raw_text: str) -> list[ParsedSection]:
    """Parse text by markdown headings (# Chapter / # Section) preserving hierarchy."""
    lines = raw_text.split("\n")
    sections: list[ParsedSection] = []

    current_heading = "General Overview"
    current_lines: list[str] = []
    page_counter = 1

    heading_regex = re.compile(r"^(#{1,3})\s+(.+)$")

    for line in lines:
        match = heading_regex.match(line.strip())
        if match:
            # Save preceding section if non-empty
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append(
                        ParsedSection(
                            heading_path=current_heading,
                            content=body,
                            page_number=page_counter,
                        )
                    )
                    page_counter += 1
                current_lines = []
            current_heading = match.group(2).strip()
        else:
            current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append(
                ParsedSection(
                    heading_path=current_heading,
                    content=body,
                    page_number=page_counter,
                )
            )

    return sections
