from __future__ import annotations

from collections.abc import Iterator

from document_processing.types import ExtractedSection


def split_text(
    text: str, *, max_chars: int = 4000, overlap: int = 300
) -> Iterator[str]:
    if max_chars < 1 or overlap < 0 or overlap >= max_chars:
        raise ValueError("Chunk limits are invalid.")
    remaining = text.strip()
    while remaining:
        if len(remaining) <= max_chars:
            yield remaining
            break
        boundary = remaining.rfind("\n", 0, max_chars)
        if boundary < max_chars // 2:
            boundary = remaining.rfind(" ", 0, max_chars)
        if boundary < max_chars // 2:
            boundary = max_chars
        chunk = remaining[:boundary].strip()
        if chunk:
            yield chunk
        next_start = max(boundary - overlap, 1)
        remaining = remaining[next_start:].lstrip()


def chunk_sections(
    sections: tuple[ExtractedSection, ...], *, max_chars: int = 4000
) -> tuple[ExtractedSection, ...]:
    chunks: list[ExtractedSection] = []
    for section in sections:
        for text in split_text(section.text, max_chars=max_chars):
            chunks.append(
                ExtractedSection(
                    ordinal=len(chunks) + 1,
                    title=section.title,
                    page_start=section.page_start,
                    page_end=section.page_end,
                    text=text,
                )
            )
    return tuple(chunks)
