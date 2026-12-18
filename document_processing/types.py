from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExtractedSection:
    ordinal: int
    title: str | None
    page_start: int | None
    page_end: int | None
    text: str


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    text: str
    sections: tuple[ExtractedSection, ...]
    page_count: int | None
    scanned: bool
